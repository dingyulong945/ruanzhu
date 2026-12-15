"""8 阶段流水线编排：解析名称 → 蓝图 → 装配 → 数据/图片 → 启动体检 → 截图 → 文档 → 审计。

任一阶段失败立即抛异常终止，禁止带病继续。输出布局：
    output/<软件全称>/
        blueprint.json  manifest.json  llm_usage.json
        system/          生成的可运行 Web 系统
        screenshots/     全部功能点截图
        reports/         source_stats.json / audit.json / audit.txt / repair_log.json
        说明书.docx  源代码.docx  软著信息.json  软著信息.docx
        （交付文件统一命名：<软件名称>说明书.docx / <软件名称>代码文件.docx /
          <软件名称>著作权申报表.docx / 软著信息.json）
"""
import json
import shutil
import time
from pathlib import Path

from . import config, llm
from .naming import normalize_name, detect_industry, derive_seed, ascii_slug
from .blueprint import build_blueprint, save_blueprint, load_blueprint
from .manifest import build_manifest, save_manifest, load_manifest, load_pair
from .imager import pick_images
from .datagen import generate_seed_data
from .assembler.engine import assemble
from .runner import start_app, stop_app
from .shooter import shoot_all
from .docs.sourcecode import build_source_doc
from .docs.manual import build_manual
from .docs.info import build_info
from .audit import check_consistency, write_report, diff_runs


def _cached_blueprint_compatible(bp: dict) -> bool:
    """旧版缓存（尤其历史 LLM 蓝图）可能缺 gen 规格/结构不兼容，导致装配崩溃；
    缓存复用前做 schema 兼容校验，不合格即丢弃重建。含「定制业务」占位标签的
    旧蓝图一并失效重建（新版会从软件名推导真实行业标签）。"""
    if "定制" in (bp.get("industry_label") or ""):
        return False
    for m in bp.get("modules", []):
        fields = m.get("fields")
        if not fields:
            return False
        for f in fields:
            gen = f.get("gen") or {}
            kind = gen.get("kind")
            if f.get("type") == "enum":
                if kind != "choice" or not (gen.get("options") or gen.get("vocab")):
                    return False
            elif kind not in (None, "code", "choice", "person", "date", "int", "float",
                              "text", "image", "phone"):
                return False
    return bool(bp.get("modules"))


def generate(raw_name: str, use_llm: bool = True, out_root: Path | str | None = None,
             on_event=None, model: str = "") -> dict:
    """端到端生成。model 指定 LLM 模型（蓝图与说明书文案共用）；on_event(stage, status, info)
    在每个阶段 start/done/error 时回调，供 Web 控制台订阅实时进度。"""
    out_root = Path(out_root) if out_root else config.OUTPUT_DIR
    stage_clock = {}

    def emit(stage: str, status: str, info: dict | None = None):
        if on_event:
            try:
                on_event(stage, status, info or {})
            except Exception:
                pass

    def stage_log(stage_id: str, label: str, msg: str):
        print(f"[{stage_id} {label}] {msg}")

    def begin(stage: str):
        stage_clock[stage] = time.time()
        emit(stage, "start")

    def finish(stage: str, **info):
        elapsed = round(time.time() - stage_clock.pop(stage, time.time()), 2)
        payload = {"elapsed_s": elapsed, **info}
        emit(stage, "done", payload)
        return elapsed

    def fail(stage: str, err: BaseException):
        elapsed = round(time.time() - stage_clock.pop(stage, time.time()), 2)
        emit(stage, "error", {"elapsed_s": elapsed, "error": str(err)})

    t_start = time.time()
    try:
        # ---- 阶段1：解析名称 ----
        begin("parse")
        name = normalize_name(raw_name)
        industry_key = detect_industry(name)
        seed = derive_seed(name)
        slug = ascii_slug(name)
        out_dir = out_root / name
        project_dir = out_dir / "system"
        shots_dir = out_dir / "screenshots"
        reports_dir = out_dir / "reports"
        for d in (out_dir, reports_dir):
            d.mkdir(parents=True, exist_ok=True)
        finish("parse", name=name, industry=industry_key, seed=seed)
        stage_log("1/8", "parse", f"软件全称「{name}」 行业={industry_key} 种子={seed}")

        # ---- 阶段2：蓝图（LLM#1，失败自动回落内置设计）+ 功能清单 ----
        begin("blueprint")
        # 缓存复用：同名同种子的历史 blueprint.json 直接沿用，保证菜单模块设计稳定
        bp = None
        cache_file = out_dir / "blueprint.json"
        if cache_file.exists():
            try:
                cached = load_blueprint(out_dir)
                if cached.get("software_name") == name and cached.get("seed") == seed \
                        and _cached_blueprint_compatible(cached):
                    bp = cached
                    cached["source"] = "cache"
            except Exception:
                bp = None
        if bp is None:
            bp = build_blueprint(name, industry_key, seed, slug, use_llm=use_llm, model=model)
            save_blueprint(bp, out_dir)
        manifest = build_manifest(bp)
        save_manifest(manifest, out_dir)
        finish("blueprint", source=bp["source"], modules=len(bp["modules"]), features=len(manifest))
        stage_log("2/8", "blueprint",
                  f"蓝图来源={bp['source']} 模块数={len(bp['modules'])} 功能点={len(manifest)}")

        # ---- 阶段3+4：图片落盘 → 种子数据 → 代码装配（零 LLM） ----
        begin("assets")
        # system 目录必须全新：残留的旧模块会污染源代码文档与审计统计
        if project_dir.exists():
            shutil.rmtree(project_dir)
        images = pick_images(bp, project_dir / "static")
        finish("assets", images=len(images))
        stage_log("3/8", "assets", f"选定本地图片 {len(images)} 张")

        begin("assemble")
        seed_data = generate_seed_data(bp, images)
        assemble(bp, project_dir, seed_data)
        finish("assemble", project=str(project_dir))
        stage_log("4/8", "assemble", f"代码装配完成 → {project_dir}")

        # ---- 阶段5：启动体检 ----
        begin("health")
        repair_log = []
        proc, port = start_app(project_dir, seed, repair_log)
        (reports_dir / "repair_log.json").write_text(
            json.dumps(repair_log, ensure_ascii=False, indent=2), encoding="utf-8")
        # 记录可访问性验证结果，供 Web 控制台历史任务展示访问链接
        (reports_dir / "access.json").write_text(
            json.dumps({"verified": True, "port": port,
                        "checked_at": time.strftime("%Y-%m-%d %H:%M:%S")},
                       ensure_ascii=False, indent=2), encoding="utf-8")
        finish("health", port=port, repairs=len(repair_log) - 1)
        stage_log("5/8", "health", f"启动体检通过 http://127.0.0.1:{port}")

        # ---- 阶段6：截图（任何一张失败整体终止） ----
        begin("shots")
        try:
            n_shots = shoot_all(bp, manifest, port, shots_dir)
        finally:
            stop_app(proc)
        finish("shots", count=n_shots)
        stage_log("6/8", "shots", f"截图完成 {n_shots} 张")

        # ---- 阶段7：文档组装（LLM#2 仅说明书文案，兜底模板） ----
        begin("docs")
        emit("docs", "start", {"step": "正在生成源代码文档"})
        source_stats = build_source_doc(bp, project_dir, out_dir)
        (reports_dir / "source_stats.json").write_text(
            json.dumps(source_stats, ensure_ascii=False, indent=2), encoding="utf-8")
        emit("docs", "start", {"step": "源代码文档完成，正在组装说明书（"
                              + ("AI 文案，最长约 90 秒）" if use_llm else "模板模式，秒级）")})
        build_manual(bp, manifest, shots_dir, out_dir, model=model, llm_copy=use_llm)
        emit("docs", "start", {"step": "说明书完成，正在生成申报表与软著信息"})
        build_info(bp, source_stats, out_dir)
        build_info(bp, source_stats, out_dir)
        (out_dir / "软著信息.json").write_text(json.dumps({
            "软件全称": bp["software_name"],
            "版本号": bp["version"],
            "开发完成日期": bp["completion_date"],
            "首次发表状态": "未发表",
            "软件分类": "应用软件",
            "简介": bp["intro"],
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        llm.save_usage(out_dir)
        usage = llm.usage_summary()
        finish("docs", effective_lines=source_stats["effective_lines"],
               total_pages=source_stats["total_pages"], submit_pages=source_stats["submit_pages"],
               llm_calls=usage["total_calls"], llm_tokens=usage["total_tokens"],
               llm_cost_yuan=usage["total_cost_yuan"])
        stage_log("7/8", "docs",
                  f"有效行 {source_stats['effective_lines']} 提交 {source_stats['submit_pages']} 页；"
                  f"LLM {usage['total_calls']} 次 {usage['total_tokens']} tokens")

        # ---- 阶段8：一致性校验 + AI 痕迹自检 ----
        begin("audit")
        results = check_consistency(out_dir, bp, manifest)
        passed, lines = write_report(out_dir, results)
        finish("audit", passed=passed, checks=len(results))
        for ln in lines:
            print("      " + ln)
        if not passed:
            raise RuntimeError(f"一致性校验未全部通过，详见 {reports_dir / 'audit.txt'}")

        total_s = round(time.time() - t_start, 1)
        emit("all", "done", {"elapsed_s": total_s})
        stage_log("8/8", "audit", f"全部校验通过，总耗时 {total_s}s")
        return {
            "out_dir": str(out_dir),
            "software_name": name,
            "modules": [m["name"] for m in bp["modules"]],
            "features": len(manifest),
            "effective_lines": source_stats["effective_lines"],
            "llm_cost_yuan": usage["total_cost_yuan"],
        }
    except BaseException as e:
        # 还在计时中的阶段即失败阶段
        for stage in list(stage_clock):
            fail(stage, e)
        emit("all", "error", {"error": str(e)})
        raise


def audit_all(out_root: Path | str | None = None) -> dict:
    """对 output/ 下所有运行目录重跑一致性校验，并做跨运行差异对比。"""
    out_root = Path(out_root) if out_root else config.OUTPUT_DIR
    run_dirs = {d.name: d for d in sorted(out_root.iterdir())
                if d.is_dir() and (d / "blueprint.json").exists()}
    if not run_dirs:
        raise RuntimeError(f"{out_root} 下没有可审计的运行目录（缺 blueprint.json）")

    report = {"runs": {}, "diff": None}
    for name, d in run_dirs.items():
        bp, manifest = load_pair(d)
        results = check_consistency(d, bp, manifest)
        passed, lines = write_report(d, results)
        print(f"\n===== {name} =====")
        for ln in lines:
            print("  " + ln)
        report["runs"][name] = {"pass": passed, "checks": results}

    if len(run_dirs) >= 2:
        report["diff"] = diff_runs(run_dirs)
        (out_root / "diff_report.json").write_text(
            json.dumps(report["diff"], ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n跨运行差异报告 → {out_root / 'diff_report.json'}")
        for pair, item in report["diff"]["pairwise"].items():
            print(f"  {pair}: " + "；".join(f"{k}={'是' if v else '否'}" for k, v in item.items()))

    return report
