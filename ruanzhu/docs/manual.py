"""说明书.docx：封面、概述、逐模块功能说明（每功能点配真实截图）。"""
import re
from pathlib import Path

from docx.shared import Cm, Pt

from .common import new_doc, add_heading_cn, add_para
from .. import llm, config

# 套话黑名单：渲染前强制扫描，命中即报错
BLACKLIST = [
    "先进架构", "一站式", "高效赋能", "极大提升", "保驾护航", "全方位", "行业领先",
    "卓越的", "极大地", "显著提升效率", "智能化的未来", "无缝", "生态闭环",
    "赋能企业", "降本增效", "数字化转型利器", "核心竞争力", "最佳实践",
    "强大的功能", "友好的界面", "人性化的设计", "完美的",
]


def scan_blacklist(text: str):
    hits = [w for w in BLACKLIST if w in text]
    if hits:
        raise ValueError(f"说明书文案命中套话黑名单: {hits}")


def _llm_copy(bp: dict, model: str = "") -> dict:
    """LLM 调用 #2：概述与各模块业务价值/使用逻辑（1 次）。失败则模板兜底。"""
    mod_detail = "；".join(
        f"{m['name']}（字段：{'、'.join(f['label'] for f in m['fields'][:6])}）"
        for m in bp["modules"]
    )
    prompt = f"""请为软件《{bp['software_name']}》（{bp['industry_label']}行业）撰写说明书文案。

模块清单：{mod_detail}

要求：写具体业务动作、数据字段与岗位角色，不写抽象优点，禁止出现“先进”“一站式”“赋能”“极大提升”之类套话。
每个模块写两段：value 讲业务价值（这个模块管哪些数据、解决什么业务问题、数据如何沉淀流转）；usage 讲使用逻辑（什么岗位在什么场景使用、进入页面后看到什么、按什么步骤完成一次业务处理）。

输出 JSON：
{{
  "overview": "150字左右的系统概述，说明面向的用户与岗位、覆盖的业务环节、数据如何流转",
  "modules": {{"模块名": {{"value": "80-110字的业务价值段", "usage": "80-110字的使用逻辑段"}} ...}}
}}"""
    try:
        data = llm.chat_json(
            model or config.ARK_MODEL_DOC,
            "你是一名软件文档工程师，文风朴实具体，只输出 JSON。",
            prompt, max_tokens=4000, stage="manual_copy",
            timeout=90, attempts=1, retries=0,  # 文案短超时快速回落，杜绝文档组装阶段长时间停滞
        )
        if isinstance(data.get("modules"), dict) and data.get("overview"):
            return data
    except llm.LLMError:
        pass
    return _fallback_copy(bp)


def _fallback_copy(bp: dict) -> dict:
    # 兜底：模板拼接（同样覆盖 value/usage 两个维度）
    mods = {}
    for m in bp["modules"]:
        fields = "、".join(f["label"] for f in m["fields"][:5])
        mods[m["name"]] = {
            "value": f"本模块集中登记与维护{m['name']}相关的业务数据，覆盖{fields}等关键字段。"
                     f"相关岗位在日常工作中产生的{m['name']}信息统一沉淀在本模块，避免分散记录导致的数据缺失，"
                     f"也为看板统计与其他模块的关联查询提供数据基础。",
            "usage": f"使用者在左侧菜单点击「{m['name']}」进入功能页，页面上方指标条展示当前数据分布概况；"
                     f"通过检索区按条件定位记录，需要登记新数据时点击新增按钮填写表单保存，"
                     f"日常维护可对既有记录进行编辑、删除或导出。",
        }
    return {"overview": bp["intro"], "modules": mods}


def build_manual(bp: dict, manifest: list, shots_dir: Path, out_dir: Path, model: str = "",
                 llm_copy: bool = True):
    copy = _llm_copy(bp, model=model) if llm_copy else _fallback_copy(bp)
    overview = f"{bp['intro']}\n{copy.get('overview', '')}"
    scan_blacklist(overview)

    doc = new_doc(bp["software_name"])

    # ---- 封面（不插入空段落，用段前距下沉标题；不含任何日期数据） ----
    title = add_para(doc, bp["software_name"], center=True, bold=True, size=26)
    title.paragraph_format.space_before = Pt(170)
    add_para(doc, "用 户 操 作 说 明 书", center=True, bold=True, size=20)
    sub = add_para(doc, bp["industry_label"] + "业务管理平台", center=True, size=14)
    sub.paragraph_format.space_before = Pt(110)
    doc.add_page_break()

    # ---- 1 概述 ----
    add_heading_cn(doc, "1 软件概述", 1)
    add_para(doc, bp["software_name"] + "是一套面向" + bp["industry_label"] + "业务场景的 Web 管理系统。")
    add_para(doc, overview)
    add_para(doc, "系统采用浏览器/服务器（B/S）结构，用户在浏览器中完成全部业务操作，数据集中保存在服务端数据库中。")
    doc.add_page_break()

    # ---- 2 章：登录与首页、各业务模块 ----
    chapters = {}
    for e in manifest:
        chapters.setdefault(e["chapter"], []).append(e)

    mod_intro = copy.get("modules", {})
    chapter_list = sorted(chapters)
    for idx, ch in enumerate(chapter_list):
        first = chapters[ch][0]
        if ch == 2:
            add_heading_cn(doc, f"{ch} 登录与系统首页", 1)
        else:
            mod = next((m for m in bp["modules"] if m["chapter"] == ch), None)
            if mod:
                add_heading_cn(doc, f"{ch} {mod['name']}管理", 1)
            else:
                # 系统功能章：章节标题直接取 manifest 中的模块名（如“系统功能”）
                add_heading_cn(doc, f"{ch} {first['module']}", 1)
            if mod:
                mc = mod_intro.get(mod["name"])
                if isinstance(mc, dict):
                    value, usage = mc.get("value", ""), mc.get("usage", "")
                elif isinstance(mc, str) and mc:
                    value, usage = mc, ""
                else:
                    value = f"本模块管理{mod['name']}数据。"
                    usage = ""
                if value:
                    scan_blacklist(value)
                    add_para(doc, value)
                fields_desc = "、".join(f["label"] for f in mod["fields"][:6])
                add_para(doc, f"本模块维护的记录字段包括{fields_desc}等，数据来源于日常业务登记，"
                              f"并在{bp['dashboard']['title']}中参与统计。")
                if usage:
                    scan_blacklist(usage)
                    add_para(doc, usage)
                add_para(doc, "以下为该模块的功能界面及操作说明。")
        for e in chapters[ch]:
            add_heading_cn(doc, f"{ch}.{e['seq']} {e['feature']}", 2)
            desc = e["desc"]
            scan_blacklist(desc)
            add_para(doc, desc)
            shot = shots_dir / e["screenshot"]
            if not shot.exists():
                raise FileNotFoundError(f"缺少截图: {shot}")
            # 截图段：收紧段前段后间距，图题与图片保持在同一页，图文自然衔接
            p = doc.add_paragraph()
            p.style = doc.styles["Normal"]
            pf = p.paragraph_format
            pf.space_before = Pt(6)
            pf.space_after = Pt(2)
            pf.line_spacing = 1.0
            pf.keep_with_next = True  # 图片与其下方图题不分离
            run = p.add_run()
            run.add_picture(str(shot), width=Cm(14.2))
            from docx.enum.text import WD_ALIGN_PARAGRAPH
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cap = add_para(doc, e["caption"], center=True, bold=True)
            if cap is not None and hasattr(cap, "paragraph_format"):
                cap.paragraph_format.space_before = Pt(2)
                cap.paragraph_format.space_after = Pt(10)
        # 不在章末强制分页：内容自然流动，避免图片下方大片空白与文字被整体推至下页

    out = out_dir / f"{bp['software_name']}说明书.docx"
    doc.save(str(out))
    return out
