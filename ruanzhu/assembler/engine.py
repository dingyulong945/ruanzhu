"""阶段3：代码装配引擎。blueprint + 变体池 → 完整 Flask 项目（零 LLM）。"""
import json
import random
import re
from pathlib import Path
from types import SimpleNamespace

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from .. import variants as V
from .. import manifest as MF
from .. import ui_styles
from .. import frameworks
from .. import config
from . import humanize

# ---------------- 命名生成 ----------------

_LIST_POOL = ["list_{plural}", "{mod}_list_page", "show_{plural}", "{mod}_index"]
_CREATE_POOL = ["add_{mod}", "{mod}_create", "create_{mod}", "save_new_{mod}"]
_UPDATE_POOL = ["update_{mod}", "edit_{mod}", "modify_{mod}"]
_DELETE_POOL = ["delete_{mod}", "remove_{mod}", "drop_{mod}"]
_EXPORT_POOL = ["export_{plural}", "{mod}_to_csv", "download_{plural}"]
_DETAIL_POOL = ["get_{mod}_detail", "{mod}_detail_page", "view_{mod}", "show_{mod}_info"]
_BATCH_POOL = ["batch_remove_{plural}", "{mod}_batch_delete", "bulk_delete_{plural}"]

_REPO_SUFFIX = {"feature": ("repo", "Repo"), "layered": ("dao", "Dao"), "mixed": ("store", "Store")}
_REPO_PATH = {
    "feature": "modules.{id}.repo",
    "layered": "dao.{id}_dao",
    "mixed": "business.{id}.store",
}
_VIEWS_PATH = {
    "feature": "modules.{id}.views",
    "layered": "controllers.{id}_views",
    "mixed": "business.{id}.views",
}
_DB_PATH = {"feature": "db", "layered": "db", "mixed": "core.db"}
_APP_PATH = {"feature": "app", "layered": "app", "mixed": "core.app"}


def _snake(s: str) -> str:
    s = re.sub(r"(?<=[a-z0-9])([A-Z])", r"_\1", s)
    return s.lower()


def _camel(s: str) -> str:
    parts = re.split(r"[_\s]+", s)
    return "".join(p[:1].upper() + p[1:] for p in parts if p)


def py_names(bp: dict, mod: dict, v: dict) -> dict:
    """模块级 Python 函数/类名（种子决定同义池选择 + 命名风格变换）。"""
    rng = random.Random(bp["seed"] ^ (mod["id"].__hash__() & 0xFFFF))
    naming = v["naming"]

    def pick(pool):
        base = rng.choice(pool).format(mod=mod["id"], plural=mod["id"] + "s")
        return V.fn_name(base, naming, bp["seed"], rng.randrange(97))

    names = {
        "list": pick(_LIST_POOL),
        "create": pick(_CREATE_POOL),
        "update": pick(_UPDATE_POOL),
        "delete": pick(_DELETE_POOL),
        "export": pick(_EXPORT_POOL),
        "detail": pick(_DETAIL_POOL),
        "batch": pick(_BATCH_POOL),
        "cls": _camel(mod["id"]) + _REPO_SUFFIX[v["dir_layout"]][1],
        "table": mod["id"] + "s",
    }
    # SimpleNamespace 而非 dict：dict 的 update/items 等方法名会遮蔽同名键
    return SimpleNamespace(**names)


def js_names(bp: dict) -> dict:
    seed = bp["seed"]
    return {
        "fetch": V.pick_synonym(V.SYNONYM_FETCH, seed, 1),
        "submit": V.pick_synonym(V.SYNONYM_SUBMIT, seed, 2),
        "remove": V.pick_synonym(V.SYNONYM_REMOVE, seed, 3),
        "fetch_s": _snake(V.pick_synonym(V.SYNONYM_FETCH, seed, 1)),
        "submit_s": _snake(V.pick_synonym(V.SYNONYM_SUBMIT, seed, 2)),
        "remove_s": _snake(V.pick_synonym(V.SYNONYM_REMOVE, seed, 3)),
    }


# ---------------- 主题 ----------------

PALETTES = [
    {"primary": "#2c5f8a", "sidebar": "#1e3a56", "accent": "#e8a33d", "name": "blue"},
    {"primary": "#3a7d5c", "sidebar": "#24463a", "accent": "#d9822b", "name": "green"},
    {"primary": "#7d4a3a", "sidebar": "#4a2e26", "accent": "#3aa1a1", "name": "brown"},
    {"primary": "#4a4f7d", "sidebar": "#2e3150", "accent": "#c46a9a", "name": "violet"},
    {"primary": "#0f766e", "sidebar": "#134e4a", "accent": "#f59e0b", "name": "teal"},
    {"primary": "#475569", "sidebar": "#1e293b", "accent": "#38bdf8", "name": "slate"},
    {"primary": "#9d3b4f", "sidebar": "#4a1f2b", "accent": "#5a9e6f", "name": "wine"},
    {"primary": "#8a6d2f", "sidebar": "#4a3c1e", "accent": "#4a8ab8", "name": "amber"},
]

_RADIUS_POOL = {"sharp": 2, "soft": 6, "round": 12}
_DENSITY_PADS = {"compact": (14, 16, 7), "normal": (20, 22, 10), "cozy": (26, 30, 13)}
# 列表页视图形态池：数据表格 / 数据卡片 / 表格+图文侧栏 / 大图橱窗（种子随机匹配）
_LIST_VIEWS = ["table", "cards", "split", "gallery"]


def _mix(seed: int, salt: int) -> int:
    """整数混淆：打散种子相邻 bit 的相关性，避免小种子变体集中在池首。"""
    h = (seed * 2654435761 + salt * 40503 + 0x9E3779B9) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 1274126177) & 0xFFFFFFFF
    return h ^ (h >> 16)


def build_theme(seed: int) -> dict:
    """种子 → 视觉主题（UI 样式包/色板/圆角/密度/侧栏深浅/登录页/指标卡/图表形态/菜单布局/看板布局/卡片形态）。
    与结构变体同理：纯函数映射，同种子同结果，跨运行可复现。
    样式包决定整体视觉识别（中性色/字体/圆角密度池/专属色板/追加 CSS）；
    圆角与密度在样式包各自的池内取值，色板优先从样式包专属池选取。"""
    style_pool = frameworks.get_pool(config.MULTI_FRAMEWORK)
    style_ids = list(style_pool.keys())
    style = ui_styles.ensure_contrast(style_pool[style_ids[_mix(seed, 10) % len(style_ids)]])
    if style["radius_choices"]:
        radius = style["radius_choices"][_mix(seed, 1) % len(style["radius_choices"])]
        radius_key = "custom"
    else:
        radius_key = ["sharp", "soft", "round"][_mix(seed, 1) % 3]
        radius = _RADIUS_POOL[radius_key]
    density_pool = style["density_choices"] or ["compact", "normal", "cozy"]
    density = density_pool[_mix(seed, 2) % len(density_pool)]
    pad_y, pad_x, cell_y = _DENSITY_PADS[density]
    palette_pool = style["palettes"] or PALETTES
    return {
        "palette": palette_pool[_mix(seed, 0) % len(palette_pool)],
        "style": style,
        "radius": radius,
        "radius_sm": min(radius, 5),
        "density": density,
        "pad_y": pad_y,
        "pad_x": pad_x,
        "cell_y": cell_y,
        "sidebar_mode": ["dark", "light"][_mix(seed, 3) % 2],
        "login_variant": ["card", "split"][_mix(seed, 4) % 2],
        "metric_style": ["bar-left", "top-accent", "plain"][_mix(seed, 5) % 3],
        "chart_style": ["column", "hbar"][_mix(seed, 6) % 2],
        "menu_layout": (style.get("nav_pool") or ["side", "top"])[_mix(seed, 7) % len(style.get("nav_pool") or ["side", "top"])],
        "dash_layout": ["grid", "band"][_mix(seed, 8) % 2],
        "card_style": ["left-bar", "top-line", "soft-shadow"][_mix(seed, 9) % 3],
    }


# 菜单/分组图标池（内联 SVG symbol id，见 base.html.j2 sprite）
ICON_POOL = ["i-grid", "i-list", "i-folder", "i-box", "i-chart", "i-shield",
             "i-users", "i-file", "i-truck", "i-leaf", "i-tool", "i-cube"]
GROUP_ICON_POOL = ["i-layers", "i-briefcase", "i-cogs"]


def build_context(bp: dict) -> dict:
    v = V.resolve_all(bp["seed"])
    theme = build_theme(bp["seed"])
    palette = theme["palette"]
    per_page = [8, 10, 12][bp["seed"] % 3]
    mods = []
    for mod in bp["modules"]:
        m = dict(mod)
        m["names"] = py_names(bp, mod, v)
        m["fields_table"] = [f for f in mod["fields"] if f.get("in_table")]
        m["fields_form"] = [f for f in mod["fields"] if f["type"] != "image"]
        m["field_image"] = next((f for f in mod["fields"] if f["type"] == "image"), None)
        m["field_search"] = MF.first_searchable(mod)
        m["field_enum_search"] = next((f for f in mod["fields"] if f.get("searchable") and f["type"] == "enum"), None)
        m["model_cls"] = _camel(mod["id"]) + "Model"
        m["repo_import_str"] = _REPO_PATH[v["dir_layout"]].format(id=mod["id"])
        m["models_import_str"] = {"feature": f"modules.{mod['id']}.models",
                                  "layered": "models",
                                  "mixed": f"business.{mod['id']}.models"}[v["dir_layout"]]
        m["views_import_str"] = _VIEWS_PATH[v["dir_layout"]].format(id=mod["id"])
        m["btn_create"] = MF.btn_create(bp, mod)
        m["btn_detail"] = MF.btn_detail(bp)
        m["btn_edit"] = MF.btn_edit(bp)
        m["btn_del"] = MF.btn_delete(bp)
        m["icon"] = mod.get("icon") if mod.get("icon") in ICON_POOL else ICON_POOL[_mix(bp["seed"], 10 + len(mods)) % len(ICON_POOL)]
        # 列表页视图形态（数据表格 / 数据卡片 / 表格+图文侧栏 / 大图橱窗），种子决定，同模块跨运行一致；
        # 行业蓝图可为特定模块指定视图（如商品浏览 → gallery 橱窗）
        m["list_view"] = mod.get("view") or _LIST_VIEWS[_mix(bp["seed"], 20 + len(mods)) % len(_LIST_VIEWS)]
        mods.append(m)
    # 一级菜单分组树：看板 + 各业务分组（含图标）下的二级菜单 + 系统级功能组
    mod_by_id = {mo["id"]: mo for mo in mods}
    menu_tree = []
    for gi, g in enumerate(bp.get("menu_groups") or []):
        items = [mod_by_id[mid] for mid in g.get("modules", []) if mid in mod_by_id]
        if items:
            menu_tree.append({"name": g["name"],
                              "icon": GROUP_ICON_POOL[gi % len(GROUP_ICON_POOL)],
                              "items": [{"id": it["id"], "name": it["name"],
                                         "route": it["route"], "icon": it["icon"]} for it in items]})
    # 系统级功能组：统计分析 / 消息公告 / 系统管理（报表 / 消息 / 公告 / 日志 / 设置 / 个人中心 / 帮助）
    menu_tree.append({
        "name": "统计分析", "icon": "i-chart",
        "items": [{"id": "reports", "name": "报表中心", "route": "/sys/reports", "icon": "i-report"}],
    })
    menu_tree.append({
        "name": "消息公告", "icon": "i-bell",
        "items": [
            {"id": "messages", "name": "消息中心", "route": "/sys/messages", "icon": "i-bell"},
            {"id": "notices", "name": "通知公告", "route": "/sys/notices", "icon": "i-megaphone"},
        ],
    })
    menu_tree.append({
        "name": "系统管理", "icon": "i-shield",
        "items": [
            {"id": "logs", "name": "操作日志", "route": "/sys/logs", "icon": "i-clock"},
            {"id": "settings", "name": "系统设置", "route": "/sys/settings", "icon": "i-cogs"},
            {"id": "profile", "name": "个人中心", "route": "/sys/profile", "icon": "i-user"},
            {"id": "help", "name": "帮助中心", "route": "/sys/help", "icon": "i-book"},
        ],
    })
    ctx = {"style_palettes": theme["style"]["palettes"] or PALETTES}
    ctx.update({
        "bp": bp,
        "v": v,
        "mods": mods,
        "menu_tree": menu_tree,
        "palette": palette,
        "theme": theme,
        "style": theme["style"],
        "palettes": ctx["style_palettes"],
        "themes": [{"name": p["name"], "primary": p["primary"]} for p in ctx["style_palettes"]]
                  + [{"name": "midnight", "primary": "#3b82f6"}],
        "theme_default": palette["name"],
        "css_extra": theme["style"]["css_extra"],
        "per_page": per_page,
        "js": js_names(bp),
        "repo_import": _REPO_PATH[v["dir_layout"]],
        "views_import": _VIEWS_PATH[v["dir_layout"]],
        "db_import": _DB_PATH[v["dir_layout"]],
        "app_import": _APP_PATH[v["dir_layout"]],
        "auth_import": {"feature": "auth.routes", "layered": "auth.routes", "mixed": "core.auth"}[v["dir_layout"]],
        "stats_import": {"feature": "dashboard.stats", "layered": "services.dashboard_stats", "mixed": "core.stats"}[v["dir_layout"]],
        "dash_import": {"feature": "dashboard.routes", "layered": "dashboard.routes", "mixed": "core.dashboard"}[v["dir_layout"]],
        "repo_suffix": _REPO_SUFFIX[v["dir_layout"]][0],
        "models_import": {"feature": "modules.{id}.models", "layered": "models", "mixed": "business.{id}.models"}[v["dir_layout"]],
        "btn": {
            "create": MF.btn_create, "edit": MF.btn_edit, "delete": MF.btn_delete,
            "search": MF.btn_search, "export": MF.btn_export, "detail": MF.btn_detail,
        },
        "headers": MF.table_headers,
        "snake": _snake,
        "camel": _camel,
    })
    return ctx


# ---------------- 装配 ----------------

def assemble(bp: dict, project_dir: Path, seed_data: dict):
    ctx = build_context(bp)
    env = Environment(
        loader=FileSystemLoader(str(Path(__file__).parent / "templates")),
        trim_blocks=True, lstrip_blocks=True, keep_trailing_newline=True,
        undefined=StrictUndefined,
    )
    v = ctx["v"]
    layout = v["dir_layout"]
    proj = project_dir
    (proj / "data").mkdir(parents=True, exist_ok=True)

    def w(rel: str, content: str):
        p = proj / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

    def r(name: str, extra: dict | None = None) -> str:
        c = dict(ctx)
        if extra:
            c.update(extra)
        return env.get_template(name).render(**c)

    # --- 核心文件 ---
    w("run_server.py", r("run_server.py.j2"))
    w("requirements.txt", r("requirements.txt.j2"))
    w("start.sh", r("start.sh.j2"))
    w("config.py", r("config.py.j2"))
    w("utils.py", r("utils.py.j2"))
    w("blueprint_data.py", r("blueprint_data.py.j2"))
    w("schema.sql", r("schema.sql.j2"))
    db_tpl = "db_qb.py.j2" if v["dal"] == "query_builder" else "db_base.py.j2"
    w(f"{_DB_PATH[layout].replace('.', '/')}.py", r(db_tpl))
    w("seed.py", r("seed.py.j2"))

    # --- 鉴权与看板 ---
    if layout == "mixed":
        auth_rel, dash_rel = "core/auth.py", "core/dashboard.py"
    else:
        auth_rel, dash_rel = "auth/routes.py", "dashboard/routes.py"
    w(auth_rel, r("auth.py.j2"))
    w(dash_rel, r("dashboard.py.j2"))
    if layout != "mixed":
        w("auth/__init__.py", "")
        w("dashboard/__init__.py", "")
    if layout == "feature":
        w("dashboard/stats.py", r("stats.py.j2"))
    elif layout == "layered":
        w("services/dashboard_stats.py", r("stats.py.j2"))
    else:
        w("core/stats.py", r("stats.py.j2"))

    # --- 业务模块 ---
    for m in ctx["mods"]:
        mid = m["id"]
        extra = {"m": m}
        repo_tpl = {"raw_sql": "repo_rawsql.py.j2", "query_builder": "repo_qb.py.j2",
                    "repository": "repo_repository.py.j2"}[v["dal"]]
        models_src = r("models.py.j2", extra)
        repo_src = r(repo_tpl, extra)
        if v["split_blueprint"]:
            views_src = r("views_bp.py.j2", extra)
        else:
            views_src = None  # 单控制器：路由在 app.py 内联
        if layout == "feature":
            w(f"modules/{mid}/__init__.py", "")
            w(f"modules/{mid}/models.py", models_src)
            w(f"modules/{mid}/repo.py", repo_src)
            if views_src:
                w(f"modules/{mid}/views.py", views_src)
        elif layout == "layered":
            if views_src:
                w(f"controllers/{mid}_views.py", views_src)
            w(f"dao/{mid}_dao.py", repo_src)
            # models 合并到根 models.py（稍后统一写）
        else:
            w(f"business/{mid}/__init__.py", "")
            w(f"business/{mid}/models.py", models_src)
            w(f"business/{mid}/store.py", repo_src)
            if views_src:
                w(f"business/{mid}/views.py", views_src)
        # 模板
        w(f"templates/{mid}/list.html", r("list.html.j2", extra))
        w(f"templates/{mid}/detail_page.html", r("detail_page.html.j2", extra))

    if layout == "layered":
        all_models = "\n\n".join(
            r("models.py.j2", {"m": m}) for m in ctx["mods"]
        )
        w("models.py", all_models)
        w("controllers/__init__.py", "")
        w("dao/__init__.py", "")

    # --- app 入口（含单控制器路由内联）---
    app_tpl = "app_single.py.j2" if not v["split_blueprint"] else "app_bp.py.j2"
    app_rel = _APP_PATH[layout].replace(".", "/") + ".py"
    w(app_rel, r(app_tpl))
    if layout == "mixed":
        w("core/__init__.py", "")

    # --- 前端 ---
    js_tpl = {"global_fn": "js_global.js.j2", "class_state": "js_class.js.j2",
              "pubsub_store": "js_pubsub.js.j2"}[v["js_paradigm"]]
    w("static/js/app.js", r(js_tpl))
    w("static/js/upload.js", r("upload.js.j2"))
    w("static/css/admin.css", r("admin.css.j2") + ctx["css_extra"])
    # 多框架模式：框架 CSS 本地化（装配期下载一次，截图与运行均走本地文件；
    # 下载失败时降级为空文件，页面仍由令牌皮肤完整呈现）
    vendor_url = ctx["theme"]["style"].get("vendor_url")
    if vendor_url:
        frameworks.fetch_vendor(vendor_url, project_dir / "static" / "vendor"
                                / ctx["theme"]["style"]["vendor_file"])
    w("templates/base.html", r("base.html.j2"))
    w("templates/login.html", r("login.html.j2"))
    w("templates/dashboard.html", r("dashboard.html.j2"))
    w("templates/reports.html", r("reports.html.j2"))
    w("templates/messages.html", r("messages.html.j2"))
    w("templates/notices.html", r("notices.html.j2"))
    w("templates/logs.html", r("logs.html.j2"))
    w("templates/settings.html", r("settings.html.j2"))
    w("templates/profile.html", r("profile.html.j2"))
    w("templates/help.html", r("help.html.j2"))
    w("templates/404.html", r("404.html.j2"))
    w("templates/500.html", r("500.html.j2"))

    # 登录页背景（离线背景库，种子驱动选取）
    from ..imager import pick_login_bg
    pick_login_bg(bp["seed"], proj / "static")

    # --- 数据 ---
    (proj / "data" / "seed_data.json").write_text(
        json.dumps(seed_data, ensure_ascii=False, indent=1), encoding="utf-8"
    )

    # --- 人工痕迹注入（确定性）---
    rng = random.Random(bp["seed"] ^ 0x5A5A)
    for p in proj.rglob("*.py"):
        if p.name in ("run_server.py",):
            continue
        humanize.humanize_py(p, rng)
    for p in proj.rglob("*.js"):
        humanize.humanize_js(p, rng)

    return ctx
