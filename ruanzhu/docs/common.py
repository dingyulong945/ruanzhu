"""docx 公共工具：纸张、页眉、页码域、标题样式。"""
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.shared import Pt, Cm

from .. import config


def new_doc(software_name: str, version: str = None) -> Document:
    doc = Document()
    # 统一 A4 纸张（python-docx 默认模板是 Letter 27.94cm，会导致分页溢出）
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    # 默认字体：宋体小四（12pt）
    style = doc.styles["Normal"]
    style.font.name = "宋体"
    style.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    style.font.size = Pt(12)
    # 页眉：仅软件全称（版本号按要求不再显示于文档）
    header = doc.sections[0].header
    hp = header.paragraphs[0]
    hp.text = software_name
    hp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    # 页脚：页码域
    footer = doc.sections[0].footer
    fp = footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _add_page_field(fp)
    return doc


def _add_page_field(paragraph):
    run = paragraph.add_run()
    fld1 = OxmlElement("w:fldChar"); fld1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve"); instr.text = "PAGE"
    fld2 = OxmlElement("w:fldChar"); fld2.set(qn("w:fldCharType"), "end")
    run._r.append(fld1); run._r.append(instr); run._r.append(fld2)


def add_heading_cn(doc, text, level):
    h = doc.add_heading(text, level=level)
    h.paragraph_format.keep_with_next = True  # 标题不孤立于页底，与后文同页
    for run in h.runs:
        run.font.name = "宋体"
        run._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    return h


def _set_first_line_indent(p):
    """段首缩进：首行缩进 2 字符（w:firstLineChars，Word 原生字符单位）。"""
    p_pr = p._p.get_or_add_pPr()
    ind = p_pr.find(qn("w:ind"))
    if ind is None:
        ind = OxmlElement("w:ind")
        p_pr.append(ind)
    ind.set(qn("w:firstLineChars"), "200")
    ind.set(qn("w:firstLine"), "480")


def add_para(doc, text, center=False, bold=False, size=None):
    p = doc.add_paragraph()
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    else:
        _set_first_line_indent(p)
    run = p.add_run(text)
    run.bold = bold
    if size:
        run.font.size = Pt(size)
    run.font.name = "宋体"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    return p
