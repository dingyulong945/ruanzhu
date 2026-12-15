"""阶段2：蓝图生成。LLM 主路径 + 内置词库零调用兜底，输出统一规格的 blueprint.json。"""
import copy
import json
import random
import re
from datetime import date, timedelta
from pathlib import Path

from . import config, llm
from .industries import get_industry

VERSION = "V1.0"

# 通用行政类模块黑名单：任何非行政行业的 LLM 蓝图中出现即剔除（跨领域混入防线）
GENERIC_OFFICE_KEYWORDS = [
    "会议室", "用章", "用印", "印章", "办公用品", "公务用车", "访客登记", "来访登记",
    "文件收发", "收发文", "公文流转", "资产台账", "固定资产", "考勤", "请假", "报销",
    "行政事务", "办公用品领用", "会议预约",
]

# 行业级黑名单豁免：该词在下列行业属于合法核心业务（如小区物业的访客登记）
BLACKLIST_EXEMPT = {
    "community_property": ["访客登记", "来访登记"],
    "campus_attendance": ["考勤", "签到", "请假", "缺勤"],  # 考勤签到软件本身即以此为业务主体
}

INDUSTRY_PKG = {
    "campus_attendance": ["campus_attend", "stu_checkin", "attend_manage"],
    "industrial_device": ["device_inspect", "equip_manage", "machine_patrol"],
    "education_training": ["train_course", "edu_manage", "course_admin"],
    "community_property": ["community_order", "property_service", "grid_dispatch"],
    "medical_care": ["nursing_manage", "clinic_care", "ward_service"],
    "catering": ["restaurant_manage", "canteen_service", "dish_admin"],
    "logistics": ["warehouse_logistics", "cargo_transport", "fleet_dispatch"],
    "agriculture": ["farm_manage", "plant_service", "agri_produce"],
    "general_office": ["office_admin", "asset_manage", "affairs_service"],
    "engineering_construction": ["eng_project", "site_manage", "build_admin"],
}

SYSTEM_PROMPT = """你是一名资深信息系统架构师，擅长根据软件名称设计中小型 Web 管理系统的业务模型。
你的输出将被程序直接解析使用，必须严格遵守 JSON 结构约定。"""


def _user_prompt(name: str, industry: dict, industry_key: str) -> str:
    if not industry:
        # 定制行业（名称未命中内置行业库）：要求 LLM 先深度解析业务领域再设计
        return f"""请为软件「{name}」设计业务模型。该软件的行业域未预置，你必须先深度解析再设计：

深度解析要求：
1. 完整识别「{name}」所属的业务领域（可拆解名称语义，结合该领域的通用商业常识）；
2. 梳理该领域软件的标准业务流程（从主业务对象到配套支撑环节）与目标用户角色；
3. 明确功能边界：只设计该软件名称直接指向的核心业务模块，禁止混入任何通用行政/办公/审批类功能（如用章、会议室、办公用品、公务用车、访客登记、文件收发、资产台账、固定资产、考勤、请假、报销等）。

基于上述解析，按以下规格设计：
1. 设计 6-8 个业务模块（建议 7 个，id 用小写英文蛇形，name 用中文且必须体现「{name}」的业务领域特征）；至少 2 个模块带行业特征字段（industry_flag=true）；
2. 每个模块 6-8 个字段：字段 id 用小写蛇形英文、label 中文；每个模块至少 1 个 enum 字段（4-5 个贴合行业的中文选项）、1 个 searchable 字段；全系统至少 2 个模块含 type="image" 字段；
3. 每个模块的 features 从 ["list","search","create","edit","delete","detail","export"] 中选取，必须含 list/search/create/edit/delete；
4. dashboard：4 个指标（引用上面模块，expr 形如 "count" / "enum:字段=某选项" / "avg:字段" / "sum:字段" / "ratio:字段=某选项"）+ 3 个图表（bar/pie，group_by 为模块内 enum 或 "__recent_days:30"）；
5. vocab：至少 3 个词表池，每池 ≥6 个贴合行业的词条（中文），供生成演示数据；
6. menu_groups：把全部模块按业务语义分成 2-4 个一级菜单组，每组 1-4 个模块，所有模块必须出现且仅出现一次，组名 2-6 个中文；
7. industry_label：3-8 字行业标签（如「宠物寄养」「校园考勤」），不得含「定制」「业务」字样；
7. intro：100-160 字的系统简介，写具体业务环节与指标，不要空话套话；
8. image_keywords：用于图片检索的英文关键词。

输出 JSON 结构：
{{
  "modules": [{{"id": "...", "name": "...", "route": "/xxx复数", "fields": [{{"name": "...", "label": "...", "type": "string|text|number|date|enum|image", "required": bool, "searchable": bool, "in_table": bool, "options": ["仅enum"], "industry_flag": bool}}], "features": [...], "industry_flag": bool}}],
  "vocab": {{"池名": ["...", ...]}},
  "menu_groups": [{{"name": "组名", "modules": ["模块id", ...]}}],
  "dashboard": {{"title": "...", "metrics": [{{"id": "...", "label": "...", "module": "模块id", "expr": "...", "unit": "..."}}], "charts": [{{"id": "c1", "type": "bar|pie", "title": "...", "module": "模块id", "group_by": "..."}}]}},
  "intro": "...",
  "industry_label": "行业标签",
  "image_keywords": "english keywords"
}}"""
    example = json.dumps(industry["modules"][0], ensure_ascii=False)[:900]
    core_mods = "、".join(m["name"] for m in industry["modules"])
    return f"""请为软件「{name}」设计业务模型。该软件属于行业域：{industry_key}（{industry['label']}）。

要求：
1. 设计 6-8 个业务模块（建议 7 个，id 用小写英文蛇形，name 用中文），**必须完整覆盖以下核心业务域**（模块名可作近义微调，但业务语义不得缺失）：{core_mods}；其中至少 2 个模块必须带明显行业特征字段（industry_flag=true）；
2. 每个模块 6-8 个字段：字段 id 用小写蛇形英文、label 中文；每个模块至少 1 个 enum 字段（4-5 个贴合行业的中文选项）、1 个 searchable 字段；全系统至少 2 个模块含 type="image" 字段；
3. 每个模块的 features 从 ["list","search","create","edit","delete","detail","export"] 中选取，必须含 list/search/create/edit/delete；
4. dashboard：4 个指标（引用上面模块，expr 形如 "count" / "enum:字段=某选项" / "avg:字段" / "sum:字段" / "ratio:字段=某选项"）+ 3 个图表（bar/pie，group_by 为模块内 enum 或 "__recent_days:30"）；
5. vocab：至少 3 个词表池，每池 ≥6 个贴合行业的词条（中文），供生成演示数据；
6. menu_groups：把全部模块按业务语义分成 2-4 个一级菜单组（如“项目运营”“安全管理”），每组 1-4 个模块，所有模块必须出现且仅出现一次，组名 2-6 个中文；
7. industry_label：3-8 字行业标签（如「宠物寄养」「校园考勤」），不得含「定制」「业务」字样；
7. intro：100-160 字的系统简介，写具体业务环节与指标，不要空话套话；
8. image_keywords：用于图片检索的英文关键词，如 "industrial machine factory equipment"。

参考字段风格示例（来自同行业既有设计，可参考但不要照抄）：
{example}

输出 JSON 结构：
{{
  "modules": [{{"id": "...", "name": "...", "route": "/xxx复数", "fields": [{{"name": "...", "label": "...", "type": "string|text|number|date|enum|image", "required": bool, "searchable": bool, "in_table": bool, "options": ["仅enum"], "industry_flag": bool}}], "features": [...], "industry_flag": bool}}],
  "vocab": {{"池名": ["...", ...]}},
  "menu_groups": [{{"name": "组名", "modules": ["模块id", ...]}}],
  "dashboard": {{"title": "...", "metrics": [{{"id": "...", "label": "...", "module": "模块id", "expr": "...", "unit": "..."}}], "charts": [{{"id": "c1", "type": "bar|pie", "title": "...", "module": "模块id", "group_by": "..."}}]}},
  "intro": "...",
  "industry_label": "行业标签",
  "image_keywords": "english keywords"
}}"""


def _derive_completion_date(seed: int) -> str:
    """开发完成日期：生成当天往前推 90~180 天内、由种子驱动的随机日期。"""
    days_back = 90 + seed % 91
    return (date.today() - timedelta(days=days_back)).isoformat()


def _pkg_name(industry_key: str, seed: int, name_ascii: str) -> str:
    if name_ascii and name_ascii != "sys":
        return name_ascii
    pool = INDUSTRY_PKG.get(industry_key, ["biz_manage"])
    return pool[seed % len(pool)]


# ---------------- 蓝图校验（LLM 输出必须通过；不通过重试/降级） ----------------
def _validate_design(design: dict) -> list:
    errs = []
    mods = design.get("modules")
    if not isinstance(mods, list) or not (5 <= len(mods) <= 9):
        return ["模块数量必须为 5-9 个"]
    seen_ids = set()
    industry_cnt = 0
    image_cnt = 0
    reserved = {"dashboard", "reports", "messages", "notices", "logs",
                "settings", "profile", "help", "login", "logout", "sys", "static"}
    for m in mods:
        mid = m.get("id", "")
        if not mid or mid in seen_ids:
            errs.append(f"模块 id 非法或重复: {mid}")
        if mid in reserved:  # 与系统级页面/框架路由冲突会导致页面被抢占
            errs.append(f"模块 id 与系统保留路由冲突: {mid}")
        seen_ids.add(mid)
        fields = m.get("fields", [])
        if len(fields) < 5:
            errs.append(f"模块 {mid} 字段不足 5 个")
        has_enum = any(f.get("type") == "enum" and f.get("options") for f in fields)
        if not has_enum:
            errs.append(f"模块 {mid} 缺少 enum 字段")
        if any(f.get("type") == "image" for f in fields):
            image_cnt += 1
        if m.get("industry_flag") or any(f.get("industry_flag") for f in fields):
            industry_cnt += 1
        for f in fields:
            if f.get("type") == "enum" and not f.get("options"):
                errs.append(f"{mid}.{f.get('name')} enum 缺 options")
    if industry_cnt < 2:
        errs.append("行业特征模块不足 2 个")
    if image_cnt < 1:
        errs.append("缺少 image 字段模块")
    db = design.get("dashboard", {})
    if len(db.get("metrics", [])) < 4:
        errs.append("看板指标不足 4 个")
    if len(db.get("charts", [])) < 2:
        errs.append("看板图表不足 2 个")
    vocab = design.get("vocab", {})
    if not isinstance(vocab, dict) or len(vocab) < 1:
        errs.append("缺少词表 vocab")
    for k, pool in (vocab or {}).items():
        if not isinstance(pool, list) or len(pool) < 6:
            errs.append(f"词表 {k} 词条不足 6 个")
    if not design.get("intro") or len(design["intro"]) < 60:
        errs.append("intro 过短")
    return errs


def _validate_metrics(design: dict) -> list:
    """指标/图表引用的模块与字段必须存在。"""
    errs = []
    mod_by_id = {m["id"]: {f["name"] for f in m.get("fields", [])} for m in design.get("modules", [])}
    for met in design.get("dashboard", {}).get("metrics", []):
        mod = met.get("module")
        if mod not in mod_by_id:
            errs.append(f"指标 {met.get('id')} 引用不存在的模块 {mod}")
            continue
        expr = met.get("expr", "")
        if expr.startswith(("enum:", "avg:", "sum:", "ratio:")):
            fname = expr.split(":", 1)[1].split("=")[0]
            if fname not in mod_by_id[mod]:
                errs.append(f"指标 {met.get('id')} 引用不存在的字段 {mod}.{fname}")
    for ch in design.get("dashboard", {}).get("charts", []):
        mod = ch.get("module")
        if mod not in mod_by_id:
            errs.append(f"图表 {ch.get('id')} 引用不存在的模块 {mod}")
            continue
        gb = ch.get("group_by", "")
        if not gb.startswith("__") and gb not in mod_by_id[mod]:
            errs.append(f"图表 {ch.get('id')} 引用不存在的字段 {mod}.{gb}")
    return errs


def _validate_menu_groups(design: dict) -> list:
    """一级菜单分组：2-4 组、覆盖全部模块且不重复。"""
    errs = []
    groups = design.get("menu_groups")
    mod_ids = [m.get("id") for m in design.get("modules", [])]
    if not isinstance(groups, list) or not (2 <= len(groups) <= 4):
        return ["menu_groups 必须为 2-4 个组"]
    seen = []
    for g in groups:
        if not isinstance(g, dict) or not g.get("name") or len(g.get("name", "")) > 8:
            errs.append(f"分组名非法: {g.get('name') if isinstance(g, dict) else g}")
        mods = g.get("modules", [])
        if not isinstance(mods, list) or not mods:
            errs.append(f"分组 {g.get('name')} 未包含模块")
        seen.extend(mods)
    if sorted(seen) != sorted(mod_ids):
        errs.append(f"分组未完整覆盖模块: {seen} vs {mod_ids}")
    return errs


def _auto_menu_groups(mods: list) -> list:
    """兜底分组：前 3 个模块归入「核心业务」，其余归入「运营支撑」。"""
    if len(mods) <= 3:
        return [{"name": "业务管理", "modules": [m["id"] for m in mods]}]
    head = [m["id"] for m in mods[:3]]
    tail = [m["id"] for m in mods[3:]]
    groups = [{"name": "核心业务", "modules": head}]
    if tail:
        groups.append({"name": "运营支撑", "modules": tail})
    return groups


def _relevance_probe(name: str, industry_key: str) -> tuple[list, str]:
    """返回 (行业相关性特征词列表, 软件名去通用后缀后的特征词)。
    优先取行业定义中的 relevance_keywords（覆盖行业业务链路全场景），
    缺省回落 naming.INDUSTRY_KEYWORDS 的名称识别关键词。"""
    from .naming import INDUSTRY_KEYWORDS
    ind = get_industry(industry_key)
    industry_words = ind.get("relevance_keywords") or dict(INDUSTRY_KEYWORDS).get(industry_key, [])
    core = re.sub(r"(管理系统|管理软件|管理平台|信息管理系统|系统|软件|平台)", "", name).strip()
    return industry_words, core


def _module_is_relevant(mod_name: str, fields: list, industry_words: list, core: str) -> bool:
    """模块名或任一字段 label 命中行业关键词 / 软件名特征词即视为强相关。"""
    labels = [mod_name] + [f.get("label", "") for f in fields]
    probes = industry_words + ([core] if len(core) >= 2 else [])
    for w in probes:
        if any(w in lb for lb in labels):
            return True
    # 软件名 2 字滑窗弱特征（如「装修方案管理软件」→ 装修/修方/方案）
    if len(core) >= 2:
        grams = [core[i:i + 2] for i in range(len(core) - 1)]
        if any(g in lb for g in grams for lb in labels):
            return True
    return False


def _filter_business_modules(name: str, industry_key: str, design: dict) -> dict | None:
    """业务相关性强制过滤（非行政行业生效）：
    1) 模块名命中通用行政黑名单 → 立即剔除（跨领域混入）；
    2) 过滤后模块 <5 或强相关占比 <60% → 整体判偏题，返回 None（回落内置蓝图）；
    3) 同步清理 menu_groups，分组不满足 2-4 组时按业务序自动兜底分组。
    general_office 行业本身即行政语义，豁免。"""
    if industry_key == "general_office":
        return design
    if industry_key == "custom":
        # 定制行业无词表可比：只做黑名单剔除与结构兜底，业务相关性由 audit 阶段 LLM 复核把关
        industry_words, core = [], re.sub(r"(管理系统|管理软件|管理平台|信息管理系统|系统|软件|平台)", "", name).strip()
    else:
        industry_words, core = _relevance_probe(name, industry_key)
    exempt = BLACKLIST_EXEMPT.get(industry_key, [])
    blacklist = [kw for kw in GENERIC_OFFICE_KEYWORDS if kw not in exempt]
    kept, dropped = [], []
    for m in design.get("modules", []):
        mname = m.get("name", "")
        if any(kw in mname for kw in blacklist):
            dropped.append(mname)
            continue
        kept.append(m)
    if dropped:
        print(f"[blueprint] 业务相关性过滤剔除跨领域模块: {dropped}")
    if len(kept) < 5:
        return None
    if industry_key != "custom":
        relevant = sum(1 for m in kept
                       if _module_is_relevant(m.get("name", ""), m.get("fields", []),
                                              industry_words, core))
        if relevant / len(kept) < 0.6:
            return None
    design["modules"] = kept
    keep_ids = {m["id"] for m in kept}
    groups = []
    for g in design.get("menu_groups") or []:
        mods = [mid for mid in g.get("modules", []) if mid in keep_ids]
        if mods:
            groups.append({"name": g["name"], "modules": mods})
    if not (2 <= len(groups) <= 4) or sorted(x for g in groups for x in g["modules"]) != sorted(keep_ids):
        groups = _auto_menu_groups(kept)
    design["menu_groups"] = groups
    # 看板指标/图表引用被剔除模块时一并清理
    db = design.get("dashboard") or {}
    db["metrics"] = [x for x in db.get("metrics", []) if x.get("module") in keep_ids]
    db["charts"] = [x for x in db.get("charts", []) if x.get("module") in keep_ids]
    design["dashboard"] = db
    if len(db.get("metrics", [])) < 4 or len(db.get("charts", [])) < 2:
        return None
    return design


def _from_llm(name: str, industry_key: str, seed: int, model: str = "") -> dict | None:
    model = model or config.ARK_MODEL_BLUEPRINT
    try:
        design = llm.chat_json(
            model,
            SYSTEM_PROMPT,
            _user_prompt(name, get_industry(industry_key), industry_key),
            max_tokens=9000, stage="blueprint",
        )
    except llm.LLMError as e:
        print(f"[blueprint] AI 蓝图调用失败: {str(e)[:200]}")
        return None
    errs = _validate_design(design) + _validate_metrics(design) + _validate_menu_groups(design)
    if errs:
        # 一次修复重试：把错误清单回喂
        try:
            design = llm.chat_json(
                model, SYSTEM_PROMPT,
                _user_prompt(name, get_industry(industry_key), industry_key)
                + "\n\n上一版输出存在以下问题，请修正后重新输出完整 JSON：\n" + "\n".join(errs[:20]),
                max_tokens=9000, stage="blueprint_repair",
            )
        except llm.LLMError:
            return None
        if _validate_design(design) + _validate_metrics(design) + _validate_menu_groups(design):
            return None
    # 结构合法后强制业务相关性过滤：剔除跨领域模块，整体偏题则整体拒绝
    design = _filter_business_modules(name, industry_key, design)
    if design is None:
        print(f"[blueprint] LLM 蓝图业务相关性不足，拒绝采纳（回落内置蓝图）")
        return None
    return design


def _from_builtin(name: str, industry_key: str, seed: int) -> dict:
    ind = get_industry(industry_key)
    if not ind:
        # 定制行业无内置数据：宁可拒绝生成，也不落入无关行业的模板（杜绝偏题）
        raise RuntimeError(
            f"软件「{name}」所属行业未内置（识别为 custom），且已关闭 AI 设计，"
            f"无法保证功能与业务强相关。请开启 AI 生成，或先在 ruanzhu/industries.py "
            f"补充该行业的内置定义与 naming.py 增加行业识别关键词。")
    rng = random.Random(seed)
    mods = copy.deepcopy(ind["modules"])
    if len(mods) > 7:
        # 种子化去掉多余的（保留含 image 字段的至少 2 个）
        img_mods = [m for m in mods if any(f["type"] == "image" for f in m["fields"])]
        drop_candidates = [m for m in mods if m not in img_mods] or mods
        rng.shuffle(drop_candidates)
        for m in drop_candidates[:len(mods) - 7]:
            mods = [x for x in mods if x is not m]
    rng.shuffle(mods)
    return {
        "modules": mods,
        "vocab": ind["vocab"],
        "menu_groups": ind.get("menu_groups"),
        "dashboard": ind["dashboard"],
        "intro": ind["intro"],
        "image_keywords": ind["image_keywords"]["default"],
    }


def _industry_label(design_label: str, industry_key: str, name: str) -> str:
    """行业标签：LLM 输出优先；custom 行业从软件名推导业务域；统一去掉尾部「管理」
    避免模板拼出「培训管理管理平台」这类冗余，且绝不使用「定制业务」占位词。"""
    label = (design_label or "").strip()
    if not label or "定制" in label:
        ind = get_industry(industry_key)
        if ind:
            label = ind.get("label", "")
        else:
            core = re.sub(r"(信息管理系统|管理系统|管理软件|管理平台|服务平台|记录软件|软件|系统|平台|记录)",
                          "", name).strip()
            label = core or "综合管理"
    label = re.sub(r"管理$", "", label).strip()
    return (label[:8] or "综合管理")


def build_blueprint(name: str, industry_key: str, seed: int, name_ascii: str = "sys",
                    use_llm: bool = True, model: str = "") -> dict:
    design = None
    if use_llm:
        design = _from_llm(name, industry_key, seed, model=model)
    source = "llm"
    if design is None:
        # 定制行业（未内置）且 AI 蓝图失败：区分「用户关闭 AI」与「AI 调用失败」，避免误导
        if not get_industry(industry_key) and industry_key == "custom":
            if not use_llm:
                raise RuntimeError(
                    f"软件「{name}」所属行业未内置（识别为 custom），且已关闭 AI 设计，"
                    f"无法保证功能与业务强相关。请开启 AI 生成。")
            raise RuntimeError(
                f"软件「{name}」所属行业未内置（识别为 custom），AI 蓝图生成失败"
                f"（网络波动/超时，或输出未通过业务相关性校验），请重试或更换模型；"
                f"也可先在 ruanzhu/industries.py 补充该行业内置定义实现零调用模板生成。")
        design = _from_builtin(name, industry_key, seed)
        source = "builtin"

    # 模块按菜单分组业务顺序重排：说明书章节 / 申报表叙述 / 截图编排均按业务主线展开
    order = [mid for g in (design.get("menu_groups") or [])
             for mid in g.get("modules", [])]
    if order:
        by_id = {m["id"]: m for m in design["modules"]}
        seen = set()
        ordered = [by_id[mid] for mid in order if mid in by_id and not (mid in seen or seen.add(mid))]
        design["modules"] = ordered + [m for m in design["modules"] if m["id"] not in set(order)]

    rng = random.Random(seed)
    ui_variants = {
        "add": ["新增", "添加", "新建"],
        "search": ["查询", "搜索", "检索"],
        "submit": ["提交", "保存", "确定"],
        "cancel": ["取消", "关闭"],
        "export": ["导出", "导出Excel"],
        "detail": ["查看", "详情"],
    }
    ui = {k: v[rng.randrange(len(v))] for k, v in ui_variants.items()}
    ui.update({
        "edit": "编辑", "delete": "删除", "reset": "重置",
        "login_btn": "登 录", "logout": "退出登录",
        "confirm_delete": "确认删除该条记录？删除后不可恢复。",
        "confirm_title": "操作确认",
    })

    bp = {
        "software_name": name,
        "version": VERSION,
        "completion_date": _derive_completion_date(seed),
        "published": "未发表",
        "industry_key": industry_key,
        "industry_label": _industry_label(design.get("industry_label", ""), industry_key, name),
        "seed": seed,
        "package_name": _pkg_name(industry_key, seed, name_ascii),
        "login": {"username": "admin", "password": "admin123"},
        "ui": ui,
        "modules": design["modules"],
        "menu_groups": design.get("menu_groups") or _auto_menu_groups(design["modules"]),
        "dashboard": design["dashboard"],
        "vocab": design["vocab"],
        "intro": design["intro"],
        "image_keywords": design.get("image_keywords") or get_industry(industry_key).get("image_keywords", {}).get("default", "business software management"),
        "source": source,
    }
    _normalize(bp)
    return bp


def _normalize(bp: dict):
    """补齐字段缺省值、route、features、gen 规格由 datagen 派生。"""
    for i, m in enumerate(bp["modules"]):
        m.setdefault("route", "/" + (m["id"] + "s"))
        m.setdefault("features", ["list", "search", "create", "edit", "delete", "export"])
        m.setdefault("industry_flag", any(f.get("industry_flag") for f in m["fields"]))
        m["chapter"] = 3 + i
        for f in m["fields"]:
            f.setdefault("required", False)
            f.setdefault("searchable", False)
            f.setdefault("in_table", False)
            f.setdefault("options", None)
            f.setdefault("industry_flag", False)
    # 菜单分组与模块集对齐（内置路径会按种子丢弃一个模块）
    mod_ids = [m["id"] for m in bp["modules"]]
    groups = []
    for g in bp.get("menu_groups") or []:
        mods = [mid for mid in g.get("modules", []) if mid in mod_ids]
        if mods:
            groups.append({"name": g["name"], "modules": mods})
    covered = [mid for g in groups for mid in g["modules"]]
    if sorted(covered) != sorted(mod_ids):
        remain = [mid for mid in mod_ids if mid not in covered]
        if groups and remain:
            groups[-1]["modules"].extend(remain)
        else:
            groups = _auto_menu_groups(bp["modules"])
    bp["menu_groups"] = groups


def save_blueprint(bp: dict, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "blueprint.json").write_text(
        json.dumps(bp, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def load_blueprint(out_dir: Path) -> dict:
    return json.loads((out_dir / "blueprint.json").read_text(encoding="utf-8"))
