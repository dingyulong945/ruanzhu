"""源代码.docx：固定 50 行分页、无空行、整文件收录（不截断单个文件）、页眉仅软件全称、无封面页。"""
from pathlib import Path

from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

from .common import new_doc, add_para
from .. import config

# 文件收集顺序偏好：入口 → 核心 → 业务 → 模板 → 静态
ORDER_RULES = [
    "run_server.py", "app.py", "core/app.py", "config.py", "blueprint_data.py",
    "db.py", "core/db.py", "schema.sql", "seed.py",
]


def collect_files(project_dir: Path) -> list:
    """收集参与源代码文档的文件，顺序确定可复现。"""
    skip_parts = {"data", "__pycache__", ".git", "static", "node_modules"}
    files = []
    for p in sorted(project_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(project_dir)
        if any(part in skip_parts for part in rel.parts):
            continue
        if rel.name in {"server.log", "app.db", "start.sh", "requirements.txt"}:
            continue
        if p.suffix not in {".py", ".html", ".css", ".js", ".sql"}:
            continue
        files.append(rel)
    # 静态目录单独补（js/css 计入源代码）
    static = project_dir / "static"
    if static.exists():
        for p in sorted(static.rglob("*")):
            if p.is_file() and p.suffix in {".js", ".css"}:
                files.append(p.relative_to(project_dir))
    # 排序：按 ORDER_RULES 命中优先，其余按路径
    def key(rel):
        s = str(rel)
        for i, rule in enumerate(ORDER_RULES):
            if rule in s:
                return (0, i, s)
        if "auth" in s:
            return (1, 0, s)
        if "dashboard" in s or "stats" in s:
            return (1, 1, s)
        if any(x in s for x in ("modules", "controllers", "dao", "business", "services", "models")):
            return (2, 0, s)
        if "templates" in s:
            return (3, 0, s)
        return (4, 0, s)
    return sorted(set(files), key=key)


def effective_lines(files: list, project_dir: Path) -> int:
    """去空行与纯注释后的有效行数。"""
    n = 0
    for rel in files:
        text = (project_dir / rel).read_text(encoding="utf-8", errors="ignore")
        for line in text.splitlines():
            s = line.strip()
            if not s or s.startswith("#") or s.startswith("//") or s.startswith("/*") or s.startswith("*"):
                continue
            n += 1
    return n


def _banner(rel: Path) -> str:
    text = f"===== 文件: {rel} ====="
    if rel.suffix in (".py", ".sql"):
        return f"# {text}"
    if rel.suffix in (".js", ".css"):
        return f"/* {text} */"
    return f"<!-- {text} -->"


# 行宽控制（半角单位）：Courier New 9pt 半角字符宽 5.4pt，宋体全角 9pt ≈ 1.67 半角；
# 正文宽度 17.4cm ≈ 91.3 半角字符，cap 留余量，确保任何行都不触发 Word 自动折行
_LINE_CAP = 88


def _char_units(ch: str) -> float:
    return 1.0 if ord(ch) < 128 else 1.67


def split_long_line(line: str, cap: int = _LINE_CAP) -> list:
    """超宽行拆为续行（续行缩进 4 空格），杜绝自动折行破坏每页 50 行分页。"""
    if sum(_char_units(c) for c in line) <= cap:
        return [line]
    out, cur, u = [], "", 0.0
    limit = cap - 1  # 边界余量
    for c in line:
        w = _char_units(c)
        if u + w > limit:
            out.append(cur)
            cur, u = "    ", 4.0
        cur += c
        u += w
    if cur.strip():
        out.append(cur)
    return out


def paginate(lines: list, per_page: int = None) -> list:
    """按行切分固定分页：每页恰好 per_page 行。"""
    per_page = per_page or config.SOURCE_LINES_PER_PAGE
    return [lines[i:i + per_page] for i in range(0, len(lines), per_page)]


def build_source_doc(bp: dict, project_dir: Path, out_dir: Path) -> dict:
    files = collect_files(project_dir)

    # 整文件块装载：按核心优先顺序贪心收录，任何单个文件都不截断；
    # 页数预算 [SOURCE_MIN_PAGES, SOURCE_MAX_PAGES]（50 行/页），不足则继续补装。
    def file_block(rel: Path) -> list:
        text = (project_dir / rel).read_text(encoding="utf-8", errors="ignore")
        raw = [_banner(rel)] + [ln for ln in text.splitlines() if ln.strip()]
        return [s for ln in raw for s in split_long_line(ln)]

    blocks = [(rel, file_block(rel)) for rel in files]
    # 预算按拆行后段落数计：超宽行拆行带来约 6%~8% 膨胀，预留后总页数仍 ≤ 80
    budget = int(config.SOURCE_MAX_PAGES * config.SOURCE_LINES_PER_PAGE * 0.92)
    min_lines = config.SOURCE_MIN_PAGES * config.SOURCE_LINES_PER_PAGE
    chosen, acc = [], 0
    for rel, lines in blocks:
        if acc >= min_lines and acc + len(lines) > budget:
            continue  # 已达下限且装不下该文件：整文件跳过，绝不截断
        chosen.append((rel, lines))
        acc += len(lines)
    all_lines = [ln for _, ls in chosen for ln in ls]
    pages = paginate(all_lines)
    eff = effective_lines([rel for rel, _ in chosen], project_dir)

    # 全部页提交（整文件收录，页数自然落在 60~80 页区间）
    submit_pages = pages
    submit_desc = "全部页（整文件收录，无截断）"

    doc = new_doc(bp["software_name"])  # A4 纸、无封面页、无版本号，直接从正文开始
    # A4（29.7cm）上下边距 1.6cm → 正文区 26.5cm ≈ 751pt，可容纳 50 × 14.7pt = 735pt
    sec = doc.sections[0]
    sec.top_margin, sec.bottom_margin = Cm(1.6), Cm(1.6)
    sec.left_margin, sec.right_margin = Cm(1.8), Cm(1.8)
    sec.header_distance, sec.footer_distance = Cm(0.8), Cm(0.8)
    for pi, page_lines in enumerate(submit_pages):
        for li, line in enumerate(page_lines):
            p = doc.add_paragraph()
            pf = p.paragraph_format
            pf.space_before = Pt(0)
            pf.space_after = Pt(0)
            # 固定行距：50 行 × 14.7pt = 735pt，恰好占满正文区且不溢出（杜绝空白页）
            pf.line_spacing = Pt(14.7)
            if li == 0 and pi > 0:
                pf.page_break_before = True  # 段落分页属性：不产生分页符段落/空白页
            run = p.add_run(line if line.strip() else " ")
            run.font.name = "Courier New"
            run._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
            run.font.size = Pt(9)

    out = out_dir / f"{bp['software_name']}代码文件.docx"
    doc.save(str(out))
    return {
        "file_count": len(chosen),
        "total_files_scanned": len(files),
        "total_lines": len(all_lines),
        "effective_lines": eff,
        "lines_per_page": config.SOURCE_LINES_PER_PAGE,
        "total_pages": len(pages),
        "submit_pages": len(submit_pages),
        "submit_strategy": submit_desc,
        "path": str(out),
    }
