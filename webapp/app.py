"""软著生成工具 · Web 控制台

用法：
    .venv/bin/python -m webapp.app            # http://127.0.0.1:8765
    .venv/bin/python -m webapp.app --port 9000

功能：
  - 三个 Ark 模型可选（连通性一键探测）
  - 输入软件名称一键生成，实时展示 8 阶段耗时
  - LLM 每次调用的 token / 耗时 / 成本明细
  - 交付文件直接下载
  - 模型调试对话面板（多轮，逐轮统计）
"""
import argparse
import atexit
import io
import json
import os
import shutil
import threading
import time
import uuid
import zipfile
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_file, send_from_directory


def _load_dotenv():
    """手动加载项目根目录 .env（不引入 python-dotenv 依赖），须先于 ruanzhu.config 导入执行。"""
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key, val = key.strip(), val.strip().strip("'\"")
        if key and key not in os.environ:
            os.environ[key] = val


_load_dotenv()

from ruanzhu import config, llm, pipeline, runner  # noqa: E402 —— 必须在 .env 装载之后导入

app = Flask(__name__)

ROOT = Path(__file__).resolve().parent.parent

# 控制台可选模型（deepseek-v4-pro-260425 需在方舟控制台开通后可用）
MODELS = [
    {"id": "deepseek-v4-1-flash-261017", "label": "DeepSeek V4.1 Flash",
     "tier": "极速", "desc": "响应快、成本低，适合大批量生成", "price": "0.0008 元/千token"},
    {"id": "glm-5-3-flash-260828", "label": "GLM-5.3 Flash",
     "tier": "极速", "desc": "智谱新一代 Flash 模型，速度与文案质量兼得", "price": "0.0008 元/千token"},
    {"id": "doubao-seed-2-1-pro-260915", "label": "Doubao Seed 2.1 Pro",
     "tier": "均衡", "desc": "推理与文案质量均衡", "price": "0.0022 元/千token"},
    {"id": "deepseek-v4-pro-ga-260813", "label": "DeepSeek V4 Pro",
     "tier": "旗舰", "desc": "推理最深；原 260425 版未开通，此为 GA 版", "price": "0.0044 元/千token"},
]

# 运行任务表（单任务串行：同时只允许一个生成任务）
JOBS: dict = {}
JOB_LOCK = threading.Lock()
RUNNING = threading.Event()  # 是否有任务在跑

# 已启动的历史生成系统注册表：name -> {"proc", "port"}
RUNNING_APPS: dict = {}
APPS_LOCK = threading.Lock()
VERIFYING = threading.Event()  # 历史任务可访问性补验进行中


@atexit.register
def _stop_apps():
    """控制台退出时停掉所有已启动的生成系统进程。"""
    for entry in RUNNING_APPS.values():
        try:
            runner.stop_app(entry["proc"])
        except Exception:
            pass


# ---------------- 页面 ----------------
@app.get("/")
def index():
    return render_template("console.html")


# ---------------- 模型 ----------------
@app.get("/api/models")
def api_models():
    return jsonify({"models": MODELS, "busy": RUNNING.is_set()})


@app.post("/api/probe")
def api_probe():
    """模型连通性探测：一次极小调用，返回状态与耗时。"""
    data = request.get_json(force=True)
    model = data.get("model", "")
    if model not in {m["id"] for m in MODELS}:
        return jsonify({"ok": False, "error": "未知模型"}), 400
    try:
        t0 = time.time()
        # 思考模型（GLM/seed 等）reasoning token 会消耗 max_tokens 预算，
        # 给太小会导致 content 为空——探测按实际可用预算放大
        llm.chat(model, "你是连通性探针。", "回复两个字：可用", max_tokens=2000, stage="probe")
        return jsonify({"ok": True, "elapsed_s": round(time.time() - t0, 2)})
    except llm.LLMError as e:
        raw = str(e)
        # 方舟错误码翻译：欠费≠未开通，避免误导
        if "AccountOverdueError" in raw or "overdue" in raw.lower():
            msg = ("ARK 账户欠费（所有模型包括免费额度都会被拒）：请到火山方舟控制台充值结清，"
                   "或在 .env 更换已结清的 API Key 后重试")
        elif "AccessDenied" in raw or "ModelNotFound" in raw or "not exist" in raw.lower():
            msg = "该模型 ID 在当前账号不可用（未开通或 ID 不存在）：可在方舟控制台开通后重试"
        elif "401" in raw or "auth" in raw.lower():
            msg = "API Key 无效或过期：请检查 .env 的 ARK_API_KEY"
        elif "rate" in raw.lower() or "Throttl" in raw:
            msg = "触发限流：稍后重试即可"
        else:
            msg = raw[:200]
        return jsonify({"ok": False, "error": msg})


# ---------------- 生成任务 ----------------
@app.post("/api/generate")
def api_generate():
    data = request.get_json(force=True)
    name = (data.get("name") or "").strip()
    model = data.get("model") or ""
    use_llm = bool(data.get("use_llm", True))
    if not name:
        return jsonify({"error": "请输入软件名称"}), 400
    if model and model not in {m["id"] for m in MODELS}:
        return jsonify({"error": "未知模型"}), 400
    if use_llm and not config.ARK_API_KEY:
        return jsonify({"error": "未配置 ARK_API_KEY（.env），无法启用 AI 生成；"
                          "可关闭 AI 开关使用模板模式"}), 400

    with JOB_LOCK:
        if RUNNING.is_set():
            return jsonify({"error": "已有任务在执行，请等待完成"}), 409
        job_id = uuid.uuid4().hex[:12]
        JOBS[job_id] = {
            "id": job_id, "name": name, "model": model, "use_llm": use_llm,
            "status": "running", "stages": {}, "llm_calls": [], "result": None,
            "error": None, "started_at": time.time(), "elapsed_s": 0,
        }
        RUNNING.set()

    def on_event(stage, status, info):
        job = JOBS.get(job_id)
        if not job:
            return
        if stage == "all":
            job["status"] = "done" if status == "done" else "failed"
            job["elapsed_s"] = info.get("elapsed_s", 0)
            if status == "error":
                job["error"] = info.get("error", "")
        else:
            job["stages"][stage] = {"status": status, **info}
        # 附带实时 LLM 调用明细
        job["llm_calls"] = [c for c in llm.usage_summary()["calls"] if c["stage"] != "probe"]

    def worker():
        try:
            llm.reset_usage()
            summary = pipeline.generate(name, use_llm=use_llm, model=model, on_event=on_event)
            JOBS[job_id]["result"] = summary
        except BaseException as e:  # noqa: BLE001 —— 线程内兜底，错误回传给前端
            JOBS[job_id]["status"] = "failed"
            JOBS[job_id]["error"] = str(e)[:500]
        finally:
            RUNNING.clear()

    threading.Thread(target=worker, daemon=True).start()
    return jsonify({"job_id": job_id})


@app.get("/api/job/<job_id>")
def api_job(job_id):
    job = JOBS.get(job_id)
    if not job:
        return jsonify({"error": "任务不存在"}), 404
    return jsonify(job)


# ---------------- 调试对话 ----------------
@app.post("/api/chat")
def api_chat():
    """对选定模型发起多轮对话调试，逐轮返回耗时与 token。"""
    import urllib.request

    data = request.get_json(force=True)
    model = data.get("model", "")
    messages = data.get("messages") or []
    if model not in {m["id"] for m in MODELS}:
        return jsonify({"error": "未知模型"}), 400
    if not messages:
        return jsonify({"error": "消息为空"}), 400

    payload = {"model": model, "messages": messages, "max_tokens": 4000, "temperature": 0.7}
    payload.update(llm.payload_extra(model))  # 均衡档思考模型需关闭深度思考，否则超时/空回复
    req = urllib.request.Request(
        f"{config.ARK_BASE_URL}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {config.ARK_API_KEY}"},
        method="POST",
    )
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            out = json.loads(resp.read().decode("utf-8"))
    except Exception as e:  # noqa: BLE001
        return jsonify({"error": str(e)[:300]}), 502
    elapsed = round(time.time() - t0, 2)
    usage = out.get("usage", {})
    msg = out["choices"][0]["message"]
    return jsonify({
        "content": msg.get("content") or "",
        "reasoning": (msg.get("reasoning_content") or "")[:600],
        "elapsed_s": elapsed,
        "prompt_tokens": usage.get("prompt_tokens", 0),
        "completion_tokens": usage.get("completion_tokens", 0),
        "total_tokens": usage.get("total_tokens", 0),
        "cost_yuan": round(usage.get("total_tokens", 0) / 1000 * llm.model_price(model), 6),
    })


# ---------------- 历史与下载 ----------------

def _read_access(out_dir: Path) -> dict:
    f = out_dir / "reports" / "access.json"
    if f.exists():
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _verify_run(out_dir: Path) -> None:
    """启动系统验证可访问性（/login 可响应即通过），结果落盘 access.json。"""
    import urllib.request
    try:
        seed = json.loads((out_dir / "blueprint.json").read_text(encoding="utf-8")).get("seed", 1)
        proc, port = runner.start_app(out_dir / "system", seed, [])
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/login", timeout=15)
            ok_flag = True
        except Exception:
            ok_flag = False
        finally:
            runner.stop_app(proc)
        (out_dir / "reports" / "access.json").write_text(
            json.dumps({"verified": ok_flag, "port": port,
                        "checked_at": time.strftime("%Y-%m-%d %H:%M:%S")},
                       ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def _kick_legacy_verify(dirs: list) -> None:
    """对缺 access.json 的历史任务后台补验（单线程串行，避免同时启动过多系统）。"""
    if not dirs or VERIFYING.is_set():
        return
    VERIFYING.set()

    def work():
        try:
            for d in dirs:
                _verify_run(d)
        finally:
            VERIFYING.clear()

    threading.Thread(target=work, daemon=True).start()


@app.get("/api/history")
def api_history():
    runs, legacy = [], []
    if config.OUTPUT_DIR.exists():
        for d in sorted(config.OUTPUT_DIR.iterdir(), key=lambda p: p.stat().st_mtime,
                        reverse=True):
            if not (d.is_dir() and (d / "blueprint.json").exists()):
                continue
            stats_file = d / "reports" / "source_stats.json"
            stats = json.loads(stats_file.read_text(encoding="utf-8")) if stats_file.exists() else {}
            shots = len(list((d / "screenshots").glob("*.png"))) if (d / "screenshots").exists() else 0
            entry = RUNNING_APPS.get(d.name)
            running = entry and entry["proc"].poll() is None
            accessible = bool(running or _read_access(d).get("verified"))
            if not accessible and (d / "system").is_dir():
                legacy.append(d)
            runs.append({
                "name": d.name,
                "effective_lines": stats.get("effective_lines", 0),
                "shots": shots,
                "accessible": accessible,
                "mtime": time.strftime("%m-%d %H:%M", time.localtime(d.stat().st_mtime)),
            })
    _kick_legacy_verify(legacy[:6])
    return jsonify({"runs": runs[:20], "verifying": VERIFYING.is_set()})


@app.post("/api/run/<name>/launch")
def api_launch(name):
    """启动指定历史任务的生成系统，验证可访问后返回访问链接。"""
    import urllib.request
    out_dir = config.OUTPUT_DIR / name
    if not (out_dir / "blueprint.json").exists():
        return jsonify({"error": "任务不存在"}), 404
    with APPS_LOCK:
        entry = RUNNING_APPS.get(name)
        if entry and entry["proc"].poll() is None:
            return jsonify({"ok": True, "url": f"http://127.0.0.1:{entry['port']}"})
        seed = json.loads((out_dir / "blueprint.json").read_text(encoding="utf-8")).get("seed", 1)
        try:
            proc, port = runner.start_app(out_dir / "system", seed, [])
        except Exception as e:  # noqa: BLE001
            return jsonify({"error": f"系统启动失败：{str(e)[:150]}"}), 500
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/login", timeout=15)
        except Exception:
            runner.stop_app(proc)
            return jsonify({"error": "系统启动后无法访问"}), 502
        RUNNING_APPS[name] = {"proc": proc, "port": port}
    (out_dir / "reports" / "access.json").write_text(
        json.dumps({"verified": True, "port": port,
                    "checked_at": time.strftime("%Y-%m-%d %H:%M:%S")},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    return jsonify({"ok": True, "url": f"http://127.0.0.1:{port}"})


@app.get("/api/run/<name>/zip")
def api_run_zip(name):
    """交付压缩包：仅含三份 Word 文档（说明书 / 代码文件 / 著作权申报表）。"""
    out_dir = (config.OUTPUT_DIR / name).resolve()
    if not out_dir.is_dir() or out_dir.parent != config.OUTPUT_DIR.resolve():
        return jsonify({"error": "任务不存在"}), 404
    docx_files = sorted(f for f in out_dir.glob("*.docx") if not f.name.startswith("~$"))
    if len(docx_files) < 3:
        return jsonify({"error": "交付文档尚未生成完整，请先运行生成流程"}), 404
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for src in docx_files:
            zf.write(src, src.name)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name=f"{name}交付材料.zip",
                     mimetype="application/zip")


def _download_allowed(filename: str) -> bool:
    return (filename in {"软著信息.json", "blueprint.json", "manifest.json"}
            or filename.endswith(("说明书.docx", "代码文件.docx", "著作权申报表.docx")))


@app.post("/api/output/archive")
def api_output_archive():
    """归档并清空：把 output/ 打包为 zip 复制到指定文件夹，校验完整后清空 output。"""
    data = request.get_json(force=True)
    dest = (data.get("dest") or "").strip()
    if not dest:
        return jsonify({"error": "请填写归档目标文件夹"}), 400
    dest_path = Path(dest).expanduser().resolve()
    if dest_path == config.OUTPUT_DIR.resolve() or config.OUTPUT_DIR.resolve() in dest_path.parents:
        return jsonify({"error": "归档目标不能是 output 目录及其上级目录"}), 400
    if RUNNING.is_set() and any(j["status"] == "running" for j in JOBS.values()):
        return jsonify({"error": "有生成任务正在执行，请稍后再归档"}), 409
    out_root = config.OUTPUT_DIR.resolve()
    if not out_root.exists() or not any(out_root.iterdir()):
        return jsonify({"error": "output 目录为空，无需归档"}), 400

    dest_path.mkdir(parents=True, exist_ok=True)
    zip_path = dest_path / f"软著工坊output归档_{time.strftime('%Y%m%d_%H%M%S')}.zip"
    skip = ("server.log", "app.db", "__pycache__", ".DS_Store")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p in sorted(out_root.rglob("*")):
            if p.is_file() and not any(s in p.name or s in p.parts for s in skip):
                zf.write(p, p.relative_to(out_root))
    # 完整性校验通过才允许清空，失败则保留现场
    with zipfile.ZipFile(zip_path) as zf:
        bad = zf.testzip()
        n_files = len(zf.namelist())
    if bad:
        return jsonify({"error": f"归档包校验失败（{bad}），已保留 output 未清除"}), 500

    runs_cleared = sum(1 for p in out_root.iterdir())
    for p in out_root.iterdir():
        shutil.rmtree(p) if p.is_dir() else p.unlink()
    return jsonify({"ok": True, "zip": str(zip_path), "runs_cleared": runs_cleared,
                    "n_files": n_files,
                    "size_mb": round(zip_path.stat().st_size / 1048576, 1)})


@app.get("/files/<path:rel>")
def api_files(rel: str):
    target = (config.OUTPUT_DIR / rel).resolve()
    if (config.OUTPUT_DIR.resolve() not in target.parents
            and target.parent != config.OUTPUT_DIR.resolve()):
        return jsonify({"error": "非法路径"}), 403
    if not _download_allowed(target.name):
        return jsonify({"error": "仅支持下载交付文件"}), 403
    if not target.exists():
        return jsonify({"error": "文件不存在"}), 404
    return send_from_directory(target.parent, target.name, as_attachment=True)


def main():
    parser = argparse.ArgumentParser(description="软著生成工具 Web 控制台")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--no-browser", action="store_true", help="启动后不自动打开浏览器")
    args = parser.parse_args()
    # 端口监听成功才开浏览器：避免后台启动失败时浏览器空等报 CONNECTION_REFUSED
    if not args.no_browser and os.environ.get("NO_BROWSER") != "1" \
            and args.host in ("127.0.0.1", "localhost"):
        timer = threading.Timer(1.0, _open_when_ready, args=(args.host, args.port))
        timer.daemon = True
        timer.start()
    app.run(host=args.host, port=args.port, debug=False)


def _open_when_ready(host: str, port: int) -> None:
    """轮询端口监听成功后打开浏览器，最多等 60 秒；后台始终没起来就不打开。"""
    import socket
    import time
    import webbrowser
    url = f"http://{host}:{port}"
    for _ in range(60):
        try:
            with socket.create_connection((host, port), timeout=1):
                webbrowser.open(url)
                return
        except OSError:
            time.sleep(1)


if __name__ == "__main__":
    main()
