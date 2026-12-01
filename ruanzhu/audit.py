"""阶段8：一致性校验 + AI 痕迹自检 + 验收报告。全部机器可执行。"""
import json
import re
from pathlib import Path

from docx import Document

from . import llm, config
from .docs.manual import BLACKLIST, scan_blacklist
from .docs import sourcecode as SC


def _docx_text(path: Path) -> str:
    doc = Document(str(path))
    parts = [p.text for p in doc.paragraphs]
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                parts.append(cell.text)
    return "\n".join(parts)


def check_consistency(out_dir: Path, bp: dict, manifest: list) -> list:
    """名称/版本/日期逐字符比对 + 截图数 + 图题匹配。"""
    results = []

    def ok(name, passed, detail=""):
        results.append({"check": name, "pass": bool(passed), "detail": detail})

    # 1. 三份文件存在（统一命名：[软件名称]+说明书/代码文件/著作权申报表）
    n = bp["software_name"]
    files = [out_dir / f"{n}说明书.docx", out_dir / f"{n}代码文件.docx",
             out_dir / "软著信息.json", out_dir / f"{n}著作权申报表.docx"]
    ok("交付文件齐全", all(f.exists() for f in files),
       ";".join(f.name for f in files if not f.exists()) or "4 份文件齐全")

    # 2. 关键字段一致（版本号与开发日期按要求不再出现在说明书/代码文件中，
    #    仅校验申报表与软著信息.json；软件全称仍需三文件一致）
    info = json.loads((out_dir / "软著信息.json").read_text(encoding="utf-8"))
    trio = {
        "软著信息.json": info,
        "说明书.docx": _docx_text(out_dir / f"{n}说明书.docx"),
        "代码文件.docx": _docx_text(out_dir / f"{n}代码文件.docx"),
        "著作权申报表.docx": _docx_text(out_dir / f"{n}著作权申报表.docx"),
    }
    name_mismatch = []
    for fname, content in trio.items():
        actual = content.get("软件全称") if isinstance(content, dict) else (n if n in content else None)
        if actual != n:
            name_mismatch.append(fname)
    ok(f"三文件软件全称一致（{n}）", not name_mismatch,
       "不一致: " + ",".join(name_mismatch) if name_mismatch else "逐字符一致")
    for key in ("版本号", "开发完成日期"):
        target = bp["version"] if key == "版本号" else bp["completion_date"]
        mismatch = []
        for fname in ("软著信息.json", "著作权申报表.docx"):
            content = trio[fname]
            actual = content.get(key) if isinstance(content, dict) else (target if target in content else None)
            if actual != target:
                mismatch.append(fname)
        ok(f"申报表{key}一致（{target}）", not mismatch,
           "不一致: " + ",".join(mismatch) if mismatch else "一致")

    # 3. 截图数 = 功能点数，且文件非空
    shots_dir = out_dir / "screenshots"
    missing = [e["screenshot"] for e in manifest
               if not (shots_dir / e["screenshot"]).exists()
               or (shots_dir / e["screenshot"]).stat().st_size < 4096]
    ok(f"截图数 = 功能点数（{len(manifest)}）", len(missing) == 0,
       "缺失/异常: " + ",".join(missing[:5]) if missing else f"共 {len(manifest)} 张全部有效")

    # 4. 说明书图题与 manifest 一致
    manual_text = trio["说明书.docx"]
    cap_missing = [e["caption"] for e in manifest if e["caption"] not in manual_text]
    ok("图题编号与功能名称一致", not cap_missing,
       "缺失: " + ",".join(cap_missing[:5]) if cap_missing else f"{len(manifest)} 条图题全部匹配")

    # 5. 源代码 docx 行数与页数
    src_stats_path = out_dir / "reports" / "source_stats.json"
    stats = json.loads(src_stats_path.read_text(encoding="utf-8")) if src_stats_path.exists() else {}
    expected_pages = stats.get("submit_pages")
    ok("源代码有效行数 ≥ 3000",
       stats.get("effective_lines", 0) >= 3000,
       f"实际 {stats.get('effective_lines')} 行")
    ok(f"源代码每页固定 {config.SOURCE_LINES_PER_PAGE} 行", stats.get("lines_per_page") == config.SOURCE_LINES_PER_PAGE,
       f"总页数 {stats.get('total_pages')}，提交页数 {expected_pages}")
    header_ok = bp["software_name"] in _docx_header(out_dir / f"{bp['software_name']}代码文件.docx")
    ok("源代码页眉含软件全称", header_ok)

    # 6. 套话黑名单
    hits = []
    for fname in (f"{bp['software_name']}说明书.docx", f"{bp['software_name']}著作权申报表.docx"):
        try:
            scan_blacklist(_docx_text(out_dir / fname))
        except ValueError as e:
            hits.append(str(e))
    ok("文档套话黑名单扫描", not hits, "; ".join(hits) if hits else "未命中")

    # 7. AI 痕迹自检：命名熵 + 注释分布
    naming = _naming_entropy(out_dir / "system")
    ok("命名熵检查（同义命名并存）", naming["distinct_ratio"] >= 0.5,
       f"方法名 {naming['total']} 个，去重后 {naming['distinct']}，"
       f"唯一率 {naming['distinct_ratio']:.2f}")
    comment = _comment_density(out_dir / "system")
    ok("注释密度在合理区间", 2 <= comment["per_klines"] <= 60,
       f"每千行注释 {comment['per_klines']:.1f} 行")

    # 8. LLM 预算
    usage = llm.usage_summary()
    ok("LLM 调用与 token 在预算内", usage["within_budget"],
       f"{usage['total_calls']} 次调用，{usage['total_tokens']} tokens，"
       f"成本 {usage['total_cost_yuan']} 元 / 预算 {config.LLM_BUDGET_YUAN} 元")

    # 9. 菜单业务相关性：全部模块必须贴合所属行业，跨领域通用模块一律拦截
    rel = _menu_business_relevance(bp)
    ok("菜单业务相关性（100% 行业专属）", rel["pass"], rel["detail"])

    return results


def _menu_business_relevance(bp: dict) -> dict:
    """逐模块校验业务相关性：行政黑名单零容忍 + 行业关键词强匹配。
    general_office 行业本身即行政语义，整体豁免；行业级豁免词见 BLACKLIST_EXEMPT。"""
    from .blueprint import (GENERIC_OFFICE_KEYWORDS, BLACKLIST_EXEMPT,
                            _relevance_probe, _module_is_relevant)

    industry_key = bp.get("industry_key", "")
    mods = bp.get("modules", [])
    if industry_key == "general_office":
        return {"pass": True, "detail": f"行政综合类软件，{len(mods)} 个模块均为行政业务域"}
    exempt = BLACKLIST_EXEMPT.get(industry_key, [])
    blacklist = [kw for kw in GENERIC_OFFICE_KEYWORDS if kw not in exempt]
    hit_blacklist = [m["name"] for m in mods
                     if any(kw in m.get("name", "") for kw in blacklist)]
    if hit_blacklist:
        return {"pass": False, "detail": "混入通用行政模块: " + "、".join(hit_blacklist)}
    if industry_key == "custom":
        # 定制行业无预置词表：LLM 复核业务相关性（custom 必为 LLM 生成路径）
        return _llm_relevance_review(bp.get("software_name", ""), mods)
    industry_words, core = _relevance_probe(bp.get("software_name", ""), industry_key)
    irrelevant = [m["name"] for m in mods
                  if not _module_is_relevant(m.get("name", ""), m.get("fields", []),
                                             industry_words, core)]
    if irrelevant:
        return {"pass": False, "detail": f"与「{bp.get('software_name')}」业务无关的模块: " + "、".join(irrelevant)}
    return {"pass": True, "detail": f"{len(mods)} 个菜单模块全部命中 {industry_key} 行业特征（{bp.get('industry_label', '')}）"}


def _llm_relevance_review(software_name: str, mods: list) -> dict:
    """定制行业的业务相关性由 LLM 复核：逐模块判定是否属于软件名称指向的业务域。
    LLM 不可用时保守拦截（宁可拒绝交付，不放过跨领域混入）。"""
    listing = "\n".join(
        f"- {m.get('name', '')}（字段: " + "、".join(f.get("label", "") for f in m.get("fields", [])[:4]) + "）"
        for m in mods)
    try:
        data = llm.chat_json(
            config.ARK_MODEL_DOC,
            "你是软件业务分析师，判定功能模块与软件业务域的相关性，只输出 JSON。",
            f"软件名称：「{software_name}」。\n请判定下列模块是否都属于该软件名称直接指向的核心业务域"
            f"（通用行政/办公/审批类一律视为无关；与名称业务域直接相关的配套业务视为相关）：\n{listing}\n\n"
            '输出格式：{"unrelated": ["与业务无关的模块名"], "reason": "一句话理由"}。'
            '若全部相关则 unrelated 为空数组。',
            max_tokens=800, stage="audit_relevance",
        )
        unrelated = [x for x in (data.get("unrelated") or []) if isinstance(x, str)]
        if unrelated:
            return {"pass": False, "detail": f"LLM 复核判定与「{software_name}」业务无关的模块: " + "、".join(unrelated)}
        return {"pass": True, "detail": f"{len(mods)} 个模块经 LLM 复核全部属于「{software_name}」业务域"}
    except llm.LLMError as e:
        return {"pass": False, "detail": f"LLM 相关性复核不可用，保守拦截: {str(e)[:120]}"}


def _docx_header(path: Path) -> str:
    doc = Document(str(path))
    return "\n".join(p.text for p in doc.sections[0].header.paragraphs)


def _naming_entropy(project_dir: Path) -> dict:
    names = []
    for p in project_dir.rglob("*.py"):
        text = p.read_text(encoding="utf-8", errors="ignore")
        names += re.findall(r"def\s+([a-zA-Z_][a-zA-Z0-9_]*)", text)
    for p in project_dir.rglob("*.js"):
        text = p.read_text(encoding="utf-8", errors="ignore")
        names += re.findall(r"function\s+([a-zA-Z_$][\w$]*)", text)
    total = len(names)
    distinct = len(set(names))
    return {"total": total, "distinct": distinct,
            "distinct_ratio": distinct / total if total else 0}


def _comment_density(project_dir: Path) -> dict:
    code_lines = comment_lines = 0
    for p in list(project_dir.rglob("*.py")) + list(project_dir.rglob("*.js")):
        for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
            s = line.strip()
            if not s:
                continue
            if s.startswith("#") or s.startswith("//"):
                comment_lines += 1
            else:
                code_lines += 1
    per_k = comment_lines * 1000 / code_lines if code_lines else 0
    return {"code_lines": code_lines, "comment_lines": comment_lines, "per_klines": per_k}


# ---------------- 跨运行差异对比（验收用） ----------------

def diff_runs(run_dirs: dict) -> dict:
    """run_dirs: {名称: out_dir}。对比模块/字段/目录/变体。"""
    report = {"runs": {}, "pairwise": {}}
    for name, d in run_dirs.items():
        bp = json.loads((d / "blueprint.json").read_text(encoding="utf-8"))
        tree = sorted(str(p.relative_to(d / "system"))
                      for p in (d / "system").rglob("*") if p.is_file()
                      and "app.db" not in p.name and "server.log" not in p.name
                      and "__pycache__" not in str(p) and "data/" not in str(p.relative_to(d / "system")))
        from . import variants as V
        report["runs"][name] = {
            "modules": [m["name"] for m in bp["modules"]],
            "fields": {m["name"]: [f["name"] for f in m["fields"]] for m in bp["modules"]},
            "variant": V.variant_signature(bp["seed"]),
            "file_count": len(tree),
            "tree_sample": tree[:12],
        }
    names = list(run_dirs)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = report["runs"][names[i]], report["runs"][names[j]]
            common = set(a["modules"]) & set(b["modules"])
            report["pairwise"][f"{names[i]} vs {names[j]}"] = {
                "模块重合": len(common),
                "模块集不同": a["modules"] != b["modules"],
                "字段schema不同": a["fields"] != b["fields"],
                "结构变体不同": a["variant"] != b["variant"],
                "目录树不同": a["tree_sample"] != b["tree_sample"],
            }
    return report


def write_report(out_dir: Path, results: list):
    rp = out_dir / "reports"
    rp.mkdir(exist_ok=True)
    (rp / "audit.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    passed = all(r["pass"] for r in results)
    lines = [f"{'✓' if r['pass'] else '✗'} {r['check']}: {r['detail']}" for r in results]
    (rp / "audit.txt").write_text("\n".join(lines) + f"\n\n总计: {sum(r['pass'] for r in results)}/{len(results)} 通过\n",
                                  encoding="utf-8")
    return passed, lines
