"""成熟前端框架主题：多框架模式（config.MULTI_FRAMEWORK=1）下并入样式池。

每个框架主题 = 本地化框架 CSS（装配时下载到 system/static/vendor/，失败自动降级
为纯令牌皮肤）+ 框架设计语言的桥接 CSS + 可选的导航标记适配。与 CSS 样式包共用
同一套令牌 schema 与业务模板，业务逻辑零改动。
"""
import urllib.request

from . import ui_styles


def fetch_vendor(url: str, dest) -> bool:
    """框架 CSS 本地化，三级策略：内置资产直接复制（离线确定、加载快）→ CDN 下载 →
    占位文件降级（页面仍由令牌皮肤完整呈现，截图与功能不受影响）。"""
    from . import config
    dest.parent.mkdir(parents=True, exist_ok=True)
    bundled = config.ASSETS_DIR / "vendor" / dest.name
    if bundled.exists() and bundled.stat().st_size > 10000:
        dest.write_bytes(bundled.read_bytes())
        return True
    try:
        data = urllib.request.urlopen(url, timeout=15).read()
        if len(data) < 10000:  # 过短视为异常响应
            raise ValueError("响应过短")
        dest.write_bytes(data)
        return True
    except Exception:
        dest.write_bytes("/* vendor css 获取失败，已降级为内置令牌皮肤 */".encode("utf-8"))
        return False


FRAMEWORK_STYLES = {
    "bootstrap5": {
        "nav_pool": ["side", "top"],
        "id": "bootstrap5", "label": "Bootstrap 5 组件风",
        "framework": "Bootstrap 5.3",
        "vendor_url": "https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css",
        "vendor_file": "bootstrap.min.css",
        "neutrals": {
            "bg": "#f8f9fa", "card": "#ffffff", "line": "#dee2e6", "line_strong": "#ced4da",
            "text": "#212529", "text_secondary": "#6c757d", "muted": "#adb5bd",
            "surface2": "#f8f9fa", "surface3": "#fcfcfd", "input_bg": "#ffffff",
            "shadow1": "0 1px 2px rgba(33, 37, 41, 0.075)",
            "shadow2": "0 0.5rem 1rem rgba(33, 37, 41, 0.15)",
            "shadow3": "0 1rem 2rem rgba(33, 37, 41, 0.18)",
        },
        "font_body": ('system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", '
                      '"PingFang SC", "Microsoft YaHei", sans-serif'),
        "palettes": [
            {"primary": "#0d6efd", "sidebar": "#212529", "accent": "#ffc107", "name": "bsblue"},
            {"primary": "#198754", "sidebar": "#1a2e24", "accent": "#fd7e14", "name": "bsgreen"},
            {"primary": "#6f42c1", "sidebar": "#241a30", "accent": "#20c997", "name": "bspurple"},
        ],
        "radius_choices": [6], "density_choices": ["normal"],
        "css_extra": """
/* —— Bootstrap 5 桥接层：框架 CSS 负责基线组件，此层把自有类对齐 BS 设计语言 —— */
.topnav.navbar { padding-top: 0.6rem; padding-bottom: 0.6rem; }
.topnav.navbar .tn-item, .topnav.navbar .tn-label { font-weight: 500; border-radius: .375rem; }
.topnav.navbar .tn-item.active, .topnav.navbar .tn-label { background: rgba(255,255,255,.18); }
.table-list { --bs-table-bg: transparent; }
.table-list tbody tr:hover { background: rgba(var(--bs-emphasis-color-rgb, 33,37,41), .04); }
.table-list thead th { border-bottom: 2px solid var(--line-strong); font-size: .82rem; text-transform: none; }
.tag { display: inline-block; padding: .35em .65em; font-size: .78em; font-weight: 600; border-radius: .375rem; }
.btn-login { font-weight: 500; }
.card { border: 1px solid var(--line); border-radius: .5rem; }
.menu-item, .menu-sub-item { border-radius: .375rem; }
""",
    },
    "nes": {
        "nav_pool": ["top", "rail"],
        "id": "nes", "label": "NES 像素复古",
        "framework": "NES.css 2.3",
        "vendor_url": "https://cdn.jsdelivr.net/npm/nes.css@2.3.0/css/nes.min.css",
        "vendor_file": "nes.min.css",
        "neutrals": {
            "bg": "#f8f8f8", "card": "#ffffff", "line": "#212529", "line_strong": "#212529",
            "text": "#212529", "text_secondary": "#495057", "muted": "#868e96",
            "surface2": "#f1f3f5", "surface3": "#f8f9fa", "input_bg": "#ffffff",
            "shadow1": "4px 4px 0 #212529", "shadow2": "6px 6px 0 #212529",
            "shadow3": "8px 8px 0 #212529",
        },
        "font_body": '"Courier New", "Fusion Pixel", "Zpix", ui-monospace, monospace',
        "palettes": [
            {"primary": "#2c5f8a", "sidebar": "#1e3a56", "accent": "#e8a33d", "name": "nesblue"},
            {"primary": "#8a2c4b", "sidebar": "#4a1e2e", "accent": "#3ec8d8", "name": "nesred"},
        ],
        "radius_choices": [0], "density_choices": ["compact"],
        "css_extra": """
/* —— NES 桥接：硬偏移阴影 + 像素下压 + 方块指示器 —— */
* { text-shadow: none !important; }
.tag { border: 2px solid var(--line); box-shadow: 2px 2px 0 var(--line); border-radius: 0; }
.menu-item.active, .tn-item.active { box-shadow: inset 3px 0 0 var(--primary); }
.btn-login { border: 3px solid #212529; box-shadow: 3px 3px 0 #212529; border-radius: 0; }
.btn-login:active { transform: translate(3px, 3px); box-shadow: none; }
.table-list { border-collapse: separate; border-spacing: 0; }
.table-list thead th { border-bottom: 3px solid var(--line); }
""",
    },
    "terminal": {
        "nav_pool": ["rail"],
        "id": "terminal", "label": "终端黑客",
        "framework": "terminal.css 0.7",
        "vendor_url": "https://cdn.jsdelivr.net/npm/terminal.css@0.7.2/dist/terminal.min.css",
        "vendor_file": "terminal.min.css",
        "neutrals": {
            "bg": "#161619", "card": "#1d1d21", "line": "#2e2e34", "line_strong": "#3c3c44",
            "text": "#d8d8d8", "text_secondary": "#9a9a9a", "muted": "#6a6a6a",
            "surface2": "#242428", "surface3": "#1a1a1e", "input_bg": "#121215",
            "shadow1": "0 1px 2px rgba(0, 0, 0, 0.5)", "shadow2": "0 4px 10px rgba(0, 0, 0, 0.55)",
            "shadow3": "0 8px 20px rgba(0, 0, 0, 0.6)",
        },
        "font_body": '"SF Mono", "JetBrains Mono", Consolas, "Courier New", monospace',
        "palettes": [
            {"primary": "#98c379", "sidebar": "#101013", "accent": "#e5c07b", "name": "termgreen"},
            {"primary": "#e5a85c", "sidebar": "#141210", "accent": "#61afef", "name": "termamber"},
        ],
        "radius_choices": [2], "density_choices": ["compact", "normal"],
        "css_extra": """
/* —— terminal 桥接：提示符前缀 + 光标闪烁标题 —— */
.menu-group-head::before { content: "> "; color: var(--primary); }
.page-title::after { content: "▊"; color: var(--primary); animation: term-blink 1.2s steps(1) infinite; }
@keyframes term-blink { 50% { opacity: 0; } }
.table-list thead th { font-weight: 400; text-transform: uppercase; letter-spacing: .08em; }
.tag { border: 1px solid var(--line-strong); background: transparent; }
.btn-login, button { border-radius: 0; }
.brand-name, .topbar-title { font-weight: 700; letter-spacing: .04em; }
""",
    },
    "win98": {
        "nav_pool": ["side"],
        "id": "win98", "label": "Win98 拟物复古",
        "framework": "98.css 0.1",
        "vendor_url": "https://cdn.jsdelivr.net/npm/98.css@0.1.20/dist/98.css",
        "vendor_file": "win98.css",
        "neutrals": {
            "bg": "#c0c0c0", "card": "#c0c0c0", "line": "#808080", "line_strong": "#dfdfdf",
            "text": "#000000", "text_secondary": "#3a3a3a", "muted": "#6d6d6d",
            "surface2": "#d4d0c8", "surface3": "#c8c4bc", "input_bg": "#ffffff",
            "shadow1": "inset -1px -1px 0 #0a0a0a, inset 1px 1px 0 #ffffff",
            "shadow2": "2px 2px 0 rgba(0, 0, 0, 0.35)",
            "shadow3": "3px 3px 0 rgba(0, 0, 0, 0.4)",
        },
        "font_body": '"MS Sans Serif", "Tahoma", "Microsoft YaHei", sans-serif',
        "palettes": [
            {"primary": "#00007f", "sidebar": "#7f7f7f", "accent": "#008080", "name": "classic98"},
            {"primary": "#7f0000", "sidebar": "#8a8a8a", "accent": "#007f00", "name": "maroon98"},
        ],
        "radius_choices": [0], "density_choices": ["compact"],
        "css_extra": """
/* —— 98 桥接：浮雕边框体系替换现代投影 —— */
.card, .panel { border: 1px solid; border-color: #dfdfdf #0a0a0a #0a0a0a #dfdfdf;
  box-shadow: inset 1px 1px 0 #ffffff, inset -1px -1px 0 #808080; }
.topbar, .sidebar { border-right: 1px solid #0a0a0a; }
.btn-login { background: #c0c0c0; color: #000; border: 1px solid;
  border-color: #ffffff #0a0a0a #0a0a0a #ffffff; box-shadow: inset -1px -1px 0 #808080, inset 1px 1px 0 #dfdfdf; }
.btn-login:active { border-color: #0a0a0a #ffffff #ffffff #0a0a0a; }
.tag { background: #c0c0c0; color: #000; border: 1px solid; border-color: #dfdfdf #0a0a0a #0a0a0a #dfdfdf; }
.table-list { background: #fff; }
""",
    },
    "bulma": {
        "nav_pool": ["rail", "top"],
        "id": "bulma", "label": "Bulma 现代风",
        "framework": "Bulma 1.0",
        "vendor_url": "https://cdn.jsdelivr.net/npm/bulma@1.0.2/css/bulma.min.css",
        "vendor_file": "bulma.min.css",
        "neutrals": {
            "bg": "#fafafa", "card": "#ffffff", "line": "#e8e8e8", "line_strong": "#d6d6d6",
            "text": "#363636", "text_secondary": "#5c5c5c", "muted": "#b5b5b5",
            "surface2": "#f5f5f5", "surface3": "#fbfbfb", "input_bg": "#ffffff",
            "shadow1": "0 0.5em 1em -0.125em rgba(10, 10, 10, 0.1)",
            "shadow2": "0 0.5em 1.2em -0.1em rgba(10, 10, 10, 0.14)",
            "shadow3": "0 1em 1.8em -0.1em rgba(10, 10, 10, 0.2)",
        },
        "font_body": ('BlinkMacSystemFont, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", '
                      '"PingFang SC", "Microsoft YaHei", sans-serif'),
        "palettes": [
            {"primary": "#485fc7", "sidebar": "#2e3a59", "accent": "#ffe08a", "name": "bmlink"},
            {"primary": "#00947e", "sidebar": "#0d3d36", "accent": "#ffdd57", "name": "bmteal"},
            {"primary": "#b86bff", "sidebar": "#3a2450", "accent": "#3ec8d8", "name": "bmviolet"},
        ],
        "radius_choices": [8], "density_choices": ["normal", "cozy"],
        "css_extra": """
/* —— Bulma 桥接层 —— */
.table-list thead th { border-bottom: 2px solid var(--line-strong); font-weight: 700; }
.tag { height: auto; padding: .3em .8em; font-size: .8rem; border-radius: 4px; }
.btn-login { font-weight: 600; }
.card { border-radius: 8px; box-shadow: var(--shadow-1); }
.menu-item.active, .menu-sub-item.active { font-weight: 600; }
.topnav .tn-item, .topnav .tn-label { min-height: 2.5rem; }
""",
    },
}


def get_pool(multi_framework: bool) -> dict:
    """样式池：保险开关关闭时仅 5 套 CSS 样式包（与历史完全一致）；
    开启时并入框架主题。引擎按 _mix(seed,10) % len(pool) 选取。"""
    if not multi_framework:
        return dict(ui_styles.UI_STYLES)
    pool = dict(ui_styles.UI_STYLES)
    pool.update(FRAMEWORK_STYLES)
    return pool
