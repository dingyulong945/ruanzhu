"""manifest：单一事实源。截图器、说明书渲染器、UI 模板共享同一批文案字符串，
本模块是这些字符串的唯一计算处（assembler 渲染模板时从这里取值）。"""
import json
from pathlib import Path

from .blueprint import load_blueprint


def btn_create(bp: dict, mod: dict) -> str:
    return f"{bp['ui']['add']}{mod['name']}"


def btn_edit(bp: dict) -> str:
    return bp["ui"]["edit"]


def btn_delete(bp: dict) -> str:
    return bp["ui"]["delete"]


def btn_search(bp: dict) -> str:
    return bp["ui"]["search"]


def btn_export(bp: dict) -> str:
    return bp["ui"]["export"]


def btn_detail(bp: dict) -> str:
    return bp["ui"]["detail"]


def table_headers(mod: dict) -> list:
    return [f["label"] for f in mod["fields"] if f.get("in_table")]


def first_searchable(mod: dict) -> dict | None:
    for f in mod["fields"]:
        if f.get("searchable"):
            return f
    return None


_DESC_POOL = [
    "进入{route_title}页面后，系统以表格形式展示全部记录，支持分页浏览。",
    "打开{route_title}页面，列表默认按创建时间倒序排列，每页显示 {per_page} 条，可翻页查看。",
    "在{route_title}页面中，表格列依次为{cols}等字段，右侧提供行内操作按钮。",
]


def _mod_features(bp: dict, mod: dict) -> list:
    """生成模块功能点条目：每个模块一张完整功能界面截图（菜单点击直达）。

    说明书不再逐步演示增删改查弹窗，而是描述该功能页的整体构成：
    业务指标条 + 检索区 + 数据列表 + 操作入口，配套界面截图。"""
    ch = mod["chapter"]
    tbl_cols = table_headers(mod)
    enum_f = next((f for f in mod["fields"] if f.get("type") == "enum" and f.get("options")), None)
    search_f = first_searchable(mod)

    parts = [f"点击左侧菜单「{mod['name']}」进入本模块功能页，系统呈现完整的业务管理界面"]
    if enum_f:
        opts = "、".join(enum_f["options"][:4])
        parts.append(f"页面上方的业务指标条直观展示{enum_f['label']}分布（{opts}）与记录总数，"
                     f"使用者进入页面即可掌握当前业务的整体状况与结构占比")
    if search_f:
        seg = f"检索区支持按{search_f['label']}输入关键词查询"
        if enum_f:
            seg += f"，并可按{enum_f['label']}下拉筛选"
        parts.append(seg + "，查询结果即时刷新到列表")
    parts.append(f"列表区以表格呈现{ '、'.join(tbl_cols[:6]) }等字段，"
                 f"枚举字段以彩色标签区分状态，支持分页浏览与全选批量操作")
    parts.append(f"页面上方与行内提供{btn_create(bp, mod)}、{btn_edit(bp)}、{btn_delete(bp)}、"
                 f"{btn_export(bp)}等维护入口，单条记录可进入详情页查看全部字段与现场图片")
    desc = "。".join(parts) + "。"

    ui_texts = [mod["name"]]
    if search_f:
        ui_texts.append(search_f["label"])
    if enum_f:
        ui_texts.append(enum_f["label"])
    ui_texts.append(btn_create(bp, mod))

    return [{
        "module": mod["name"], "feature": f"{mod['name']}功能界面", "route": mod["route"],
        "action": "list", "chapter": ch, "seq": 1,
        "screenshot": f"{ch:02d}-01_{mod['name']}功能界面.png",
        "caption": f"图 {ch}-1 {mod['name']}功能界面",
        "ui_texts": ui_texts, "desc": desc, "module_id": mod["id"],
    }]


SYSTEM_PAGES = [
    ("报表中心", "/sys/reports", "汇集各业务模块记录量统计、近 6 个月业务量趋势与关键枚举字段分布，"
     "支持按模块切换查看，为管理复盘提供数据依据"),
    ("消息中心", "/sys/messages", "集中展示各业务模块生成的待办提醒与系统公告，"
     "使用者按来源与时间处理跟进，避免遗漏异常与临期事项"),
    ("通知公告", "/sys/notices", "发布系统上线、数据维护、操作规范等公告，"
     "按分类统计展示，全员可在系统内统一查阅"),
    ("操作日志", "/sys/logs", "按时间倒序记录各模块的操作时间、操作人、动作与对象，"
     "支持追溯核查，保障数据变更可审计"),
    ("系统设置", "/sys/settings", "维护列表分页条数等基础运行参数，调整后即时生效"),
    ("个人中心", "/sys/profile", "展示当前账户信息、各业务模块数据量概览与最近登录情况"),
    ("帮助中心", "/sys/help", "提供快速上手步骤与常见问题解答，帮助新用户快速掌握系统使用方法"),
]


def build_manifest(bp: dict) -> list:
    ui = bp["ui"]
    entries = [
        {
            "module": "登录与首页", "feature": "用户登录", "route": "/login", "action": "login",
            "chapter": 2, "seq": 1, "screenshot": "02-01_用户登录.png",
            "caption": "图 2-1 用户登录",
            "ui_texts": [ui["login_btn"], "用户名", "密码"],
            "desc": "打开系统地址进入登录页面，输入用户名与密码，点击“" + ui["login_btn"] + "”完成身份验证后进入系统首页。",
            "module_id": "__auth",
        },
        {
            "module": "登录与首页", "feature": "系统首页看板", "route": "/", "action": "dashboard",
            "chapter": 2, "seq": 2, "screenshot": "02-02_系统首页看板.png",
            "caption": "图 2-2 系统首页看板",
            "ui_texts": [bp["dashboard"]["title"]],
            "desc": f"登录后进入{bp['dashboard']['title']}，页面顶部展示{ '、'.join(m['label'] for m in bp['dashboard']['metrics'][:2]) }等核心指标，"
                    "中部为业务统计图表，指标数值均来自各业务模块的实时数据。",
            "module_id": "__dashboard",
        },
    ]
    for mod in bp["modules"]:
        entries.extend(_mod_features(bp, mod))

    # 系统功能章：系统级功能页各截一张（菜单点击直达，与业务章节同样的组织方式）
    sys_ch = max(m["chapter"] for m in bp["modules"]) + 1
    for i, (name, route, desc) in enumerate(SYSTEM_PAGES, 1):
        entries.append({
            "module": "系统功能", "feature": name, "route": route, "action": "system_page",
            "chapter": sys_ch, "seq": i, "screenshot": f"{sys_ch:02d}-{i:02d}_{name}功能界面.png",
            "caption": f"图 {sys_ch}-{i} {name}功能界面",
            "ui_texts": [name],
            "desc": f"点击左侧菜单「{name}」进入功能页。{desc}。",
            "module_id": f"__sys_{i}",
        })

    # 保底补足：系统级 + 业务模块功能页不足 15 张时，追加详情页/编辑弹窗截图
    seq_by_ch = {}
    for extra in _extra_candidates(bp):
        if len(entries) >= 15:
            break
        ch = extra["chapter"]
        seq_by_ch[ch] = seq_by_ch.get(ch, 1) + 1
        seq = seq_by_ch[ch]
        entries.append({
            "module": extra["module"], "feature": extra["feature"], "route": extra["route"],
            "action": extra["action"], "chapter": ch, "seq": seq,
            "screenshot": f"{ch:02d}-{seq:02d}_{extra['feature']}.png",
            "caption": f"图 {ch}-{seq} {extra['feature']}",
            "ui_texts": [extra["module"]],
            "desc": extra["desc"],
            "module_id": extra["module_id"],
        })
    return entries


def _extra_candidates(bp: dict) -> list:
    """补足截图候选：详情页 → 编辑弹窗 → 新增弹窗，均来自模块既有功能。"""
    cands = []
    for mod in bp["modules"]:
        if "detail" in mod.get("features", []):
            fields = "、".join(f["label"] for f in mod["fields"][:6])
            cands.append({
                "module": mod["name"], "feature": f"{mod['name']}详情页", "route": mod["route"],
                "action": "open_detail", "chapter": mod["chapter"], "module_id": mod["id"],
                "desc": f"在「{mod['name']}」列表中点击任一记录的详情按钮，进入详情页查看该记录全部字段"
                        f"（{fields}等）与关联图片信息，用于业务核查与存档查阅。",
            })
    for mod in bp["modules"]:
        if "edit" in mod.get("features", []):
            cands.append({
                "module": mod["name"], "feature": f"{mod['name']}编辑弹窗", "route": mod["route"],
                "action": "open_edit", "chapter": mod["chapter"], "module_id": mod["id"],
                "desc": f"在「{mod['name']}」列表中点击任一记录的编辑按钮，系统弹出编辑窗口，"
                        f"表单内回填该记录当前数据，修改后保存即更新入库。",
            })
    for mod in bp["modules"]:
        if "create" in mod.get("features", []):
            cands.append({
                "module": mod["name"], "feature": f"{mod['name']}新增弹窗", "route": mod["route"],
                "action": "open_create", "chapter": mod["chapter"], "module_id": mod["id"],
                "desc": f"在「{mod['name']}」功能页点击新增按钮，系统弹出登记窗口，"
                        f"按字段规范填写后保存，完成一条业务数据的登记。",
            })
    return cands


def save_manifest(entries: list, out_dir: Path):
    (out_dir / "manifest.json").write_text(
        json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def load_manifest(out_dir: Path) -> list:
    return json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))


def load_pair(out_dir: Path):
    return load_blueprint(out_dir), load_manifest(out_dir)
