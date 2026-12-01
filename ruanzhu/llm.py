"""Ark LLM 客户端：OpenAI 兼容、JSON 模式、token 预算记账。"""
import json
import time
import urllib.request
import urllib.error
from pathlib import Path

from . import config


class LLMError(Exception):
    pass


class BudgetExceeded(LLMError):
    pass


# 模型单价表（元 / 千 token，混合价估算；未列出的走默认价）
MODEL_PRICES = {
    "deepseek-v4-1-flash-261017": 0.0008,
    "deepseek-v4-1-flash-260910": 0.0008,
    "glm-5-3-flash-260828": 0.0008,
    "doubao-seed-2-1-pro-260915": 0.0022,
    "doubao-seed-2-1-pro-260628": 0.0022,
    "deepseek-v4-pro-260425": 0.0044,
    "deepseek-v4-pro-ga-260813": 0.0044,
}


def model_price(model: str) -> float:
    return MODEL_PRICES.get(model, config.PRICE_PER_1K)


def payload_extra(model: str) -> dict:
    """方舟 doubao/seed 系列为深度思考模型：不关闭思考时单次调用可烧掉数千
    reasoning token 并逼近超时，导致调用失败、用量统计全程为 0。"""
    if "doubao" in model or "seed" in model:
        return {"thinking": {"type": "disabled"}}
    return {}


# 全局用量记账（进程内）
_usage = {"calls": [], "total_tokens": 0, "total_cost": 0.0}


def reset_usage():
    """新一轮任务前清零进程内记账。"""
    _usage["calls"].clear()
    _usage["total_tokens"] = 0
    _usage["total_cost"] = 0.0


def usage_summary() -> dict:
    return {
        "calls": _usage["calls"],
        "total_calls": len(_usage["calls"]),
        "total_tokens": _usage["total_tokens"],
        "total_cost_yuan": round(_usage["total_cost"], 6),
        "budget_yuan": config.LLM_BUDGET_YUAN,
        "within_budget": _usage["total_cost"] <= config.LLM_BUDGET_YUAN,
    }


def save_usage(out_dir: Path):
    (out_dir / "llm_usage.json").write_text(
        json.dumps(usage_summary(), ensure_ascii=False, indent=2), encoding="utf-8"
    )


def chat(model: str, system: str, user: str, max_tokens: int = 8000, temperature: float = 0.7,
         stage: str = "", timeout: int = 300, attempts: int = 2) -> str:
    """单次调用；记录 token 用量与成本；超预算直接拒绝。"""
    est_cost = _usage["total_cost"]
    if est_cost > config.LLM_BUDGET_YUAN:
        raise BudgetExceeded(f"LLM 预算已超限: {est_cost:.4f} > {config.LLM_BUDGET_YUAN}")
    if not config.ARK_API_KEY:
        raise LLMError("未配置 ARK_API_KEY")

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    payload.update(payload_extra(model))
    req = urllib.request.Request(
        f"{config.ARK_BASE_URL}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {config.ARK_API_KEY}"},
        method="POST",
    )
    last_err = None
    for attempt in range(attempts):  # 网络层重试；蓝图级长 JSON 需要长超时，文案级可传短值快速回落
        try:
            t0 = time.time()
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            elapsed = round(time.time() - t0, 2)
            # 先记账再取内容：即便响应截断/无 content，token 用量与成本也如实入账
            usage = data.get("usage") or {}
            p_tok = usage.get("prompt_tokens", 0)
            c_tok = usage.get("completion_tokens", 0)
            total = usage.get("total_tokens", p_tok + c_tok)
            cost = total / 1000 * model_price(model)
            _usage["calls"].append({
                "stage": stage, "model": model,
                "prompt_tokens": p_tok, "completion_tokens": c_tok, "tokens": total,
                "elapsed_s": elapsed, "cost_yuan": round(cost, 6), "ts": time.time(),
            })
            _usage["total_tokens"] += total
            _usage["total_cost"] += cost
            choices = data.get("choices") or [{}]
            content = (choices[0].get("message") or {}).get("content") or ""
            return content
        except urllib.error.HTTPError as e:
            last_err = LLMError(f"Ark HTTP {e.code}: {e.read().decode('utf-8', 'ignore')[:300]}")
            if e.code in (400, 401, 403, 404):
                raise last_err  # 不可重试错误
        except (urllib.error.URLError, KeyError, json.JSONDecodeError, TimeoutError) as e:
            last_err = LLMError(f"Ark 调用异常: {e}")
        time.sleep(2 * (attempt + 1))
    raise last_err or LLMError("未知 LLM 错误")


def chat_json(model: str, system: str, user: str, max_tokens: int = 8000,
              stage: str = "", retries: int = 2, timeout: int = 300, attempts: int = 2) -> dict:
    """要求 JSON 输出并解析；解析失败自动重试。timeout/attempts 控制单次网络调用的超时与重试。"""
    sys_prompt = system + "\n输出要求：只输出一个合法的 JSON 对象，不要包含 markdown 代码块标记、注释或任何多余文字。"
    last_err = None
    for attempt in range(retries + 1):
        content = chat(model, sys_prompt, user, max_tokens=max_tokens,
                       temperature=0.4 if attempt else 0.7, stage=stage,
                       timeout=timeout, attempts=attempts)
        try:
            return _extract_json(content)
        except (json.JSONDecodeError, ValueError) as e:
            last_err = e
    raise LLMError(f"JSON 解析失败（重试 {retries} 次后）: {last_err}")


def _extract_json(text: str):
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text
        text = text.rsplit("```", 1)[0]
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("响应中未找到 JSON 对象")
    return json.loads(text[start:end + 1])
