"""软著申报表：按标准《计算机软件著作权登记申请表》格式生成，字段与附件模板一一对应。"""
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

from .common import new_doc

# 硬环境/开发环境等固定项（与附件模板一致）
HARDWARE_ENV = "处理器：Intel(R) Core(TM) i5/i7 CPU @ 2.0GHz 以上\n内存：4GB 以上\n硬盘：500GB 以上"
RUN_OS_ENV = "服务端：CentOS 7.0+ / Ubuntu 18.04+\n客户端：Chrome / Edge / Firefox 现代浏览器"
DEV_OS = "Windows 10/11"
DEV_TOOLS = "Python 3.10+\nPyCharm\nOracle、MySQL"
RUN_PLATFORM = "Windows/Linux/macOS"
SUPPORT_ENV = "Python / Flask 3.x / Oracle、MySQL / 现代浏览器"
LANGUAGE = "Python"


def _set_cell_font(cell, text, bold=False, align_center=False):
    """单元格内写多行文本，宋体小四；行间用换行拆分。"""
    cell.text = ""
    lines = text.split("\n") if text else [""]
    for i, line in enumerate(lines):
        p = cell.paragraphs[0] if i == 0 else cell.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if align_center else WD_ALIGN_PARAGRAPH.LEFT
        run = p.add_run(line)
        run.bold = bold
        run.font.name = "宋体"
        run.font.size = Pt(12)
        run._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")


def _main_functions(bp):
    """软件的主要功能：输入/处理/输出三段式，内容严格取自蓝图业务模块。"""
    mods = bp["modules"]
    input_parts, process_parts = [], []
    for m in mods:
        field_names = "、".join(f.get("label") or f["name"] for f in m["fields"][:6])
        input_parts.append(f"{m['name']}模块录入{field_names}等信息")
        desc = m.get("desc") or f"支持{field_names}等信息的登记、检索与维护"
        process_parts.append(f"{'一是' if not process_parts else ''}{m['name']}模块，{desc}")
    output_parts = [
        f"系统看板实时汇总展示{mods[0]['name']}等模块的统计数据",
        "报表中心按模块统计记录量、业务量趋势与枚举字段分布",
        "各业务列表支持导出 Excel/CSV 数据",
        "操作日志记录关键操作流水供审计追溯",
    ]
    return ("**输入功能**：" + "；".join(input_parts) + "。\n"
            "**处理功能**：" + "；".join(process_parts) + "。\n"
            "**输出功能**：" + "；".join(output_parts) + "。")


def _tech_features(bp):
    tech = (f"本软件采用 B/S 架构，后端基于 {LANGUAGE} 与 Flask 框架开发，"
            "数据层支持 Oracle、MySQL 关系型数据库，部署时按运行环境选择其一，"
            "前端采用原生 HTML/CSS/JavaScript 实现，页面样式与交互组件均为自主实现。")
    tech += ("系统按业务域划分功能模块，各模块数据表结构独立且通过业务编号关联，"
             "支持按枚举字段组合检索与分页浏览；内置数据看板与报表中心，对业务量、状态分布等指标实时汇总；"
             "操作日志覆盖关键数据变更，保障过程可追溯。")
    return tech


def build_info(bp, source_stats, out_dir):
    doc = new_doc(bp["software_name"], bp["version"])
    name, ver = bp["software_name"], bp["version"]
    industry_label = bp.get("industry_label", "通用")

    # 标题
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("计算机软件著作权登记申请表")
    run.bold = True
    run.font.size = Pt(16)
    run.font.name = "宋体"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")

    note = doc.add_paragraph()
    note.alignment = WD_ALIGN_PARAGRAPH.CENTER
    nrun = note.add_run("注意事项：一经提交无法修改，请谨慎填写！（以此表格电子资料为依据）")
    nrun.font.size = Pt(10.5)
    nrun.font.name = "宋体"
    nrun._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")

    fields = [
        ("软件全称", f"{name}{ver}"),
        ("软件简称", ""),
        ("版本号", ver),
        ("软件分类", "应用软件"),
        ("软件开发完成日期", bp.get("completion_date", "")),
        ("是否发表", bp.get("published", "未发表")),
        ("著作权人（公司名称）", ""),
        ("统一社会信用代码", ""),
        ("公司成立日期", ""),
        ("软件运行硬件环境", HARDWARE_ENV),
        ("软件运行软件环境", RUN_OS_ENV),
        ("开发该软件的操作系统", DEV_OS),
        ("软件开发环境/开发工具", DEV_TOOLS),
        ("该软件的运行平台/操作系统", RUN_PLATFORM),
        ("软件运行支撑环境/支持软件", SUPPORT_ENV),
        ("编程语言", LANGUAGE),
        ("程序量", f"{source_stats['effective_lines']} 行"),
        ("*开发目的", f"实现{name}的自动化管理，提高工作效率"),
        ("*面向领域/行业", f"{industry_label}领域"),
        ("*软件的主要功能", _main_functions(bp)),
        ("*软件的技术特点", _tech_features(bp)),
    ]
    table = doc.add_table(rows=len(fields), cols=2)
    table.style = "Table Grid"
    for ri, (k, v) in enumerate(fields):
        table.columns[0].width = Cm(4.6)
        table.columns[1].width = Cm(11.4)
        table.rows[ri].cells[0].width = Cm(4.6)
        table.rows[ri].cells[1].width = Cm(11.4)
        _set_cell_font(table.rows[ri].cells[0], k, bold=True)
        _set_cell_font(table.rows[ri].cells[1], v)

    docx_path = out_dir / f"{name}著作权申报表.docx"
    doc.save(docx_path)
    return docx_path
