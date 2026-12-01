"""UI 样式包：生成期按种子随机选定一套整体视觉识别，整站固定。

每包 = 设计令牌覆盖（中性色/字体/圆角/密度池/专属色板）+ 追加 CSS（只引用
既有 CSS 变量与稳定类名，不改动任何业务标记与逻辑）。样式选择是纯函数映射：
同种子同结果，跨运行可复现；不同题目之间差异化。
"""

# 经典企业蓝白（现状默认基线，令牌值与原 admin.css 硬编码完全一致）
_NEUTRALS_CLASSIC = {
    "bg": "#f5f7fa", "card": "#ffffff", "line": "#e5e9f0", "line_strong": "#d4dae3",
    "text": "#1f2733", "text_secondary": "#4e5969", "muted": "#86909c",
    "surface2": "#f7f9fc", "surface3": "#fbfcfe", "input_bg": "#ffffff",
    "shadow1": "0 1px 2px rgba(31, 39, 51, 0.04), 0 1px 6px rgba(31, 39, 51, 0.05)",
    "shadow2": "0 4px 10px rgba(31, 39, 51, 0.08), 0 2px 4px rgba(31, 39, 51, 0.04)",
    "shadow3": "0 8px 24px rgba(31, 39, 51, 0.14), 0 4px 8px rgba(31, 39, 51, 0.06)",
}
_FONT_CLASSIC = ('-apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", '
                 '"Hiragino Sans GB", "Microsoft YaHei", "Helvetica Neue", Arial, sans-serif')

UI_STYLES = {
    # 1. 经典中后台（保留现状）
    "classic": {
        "nav_pool": ["side", "top"],
        "id": "classic", "label": "经典企业中后台",
        "vendor_file": "",  # 纯 CSS 样式包无框架资源，base.html 条件分支直接跳过
        "neutrals": _NEUTRALS_CLASSIC,
        "font_body": _FONT_CLASSIC,
        "palettes": None,  # 全局色板池
        "radius_choices": None, "density_choices": None,  # 全局池
        "css_extra": "",
    },
    # 2. 深色控制台：暗夜底 + 锐角紧凑 + 等宽数字质感
    "darkops": {
        "nav_pool": ["rail", "side"],
        "id": "darkops", "label": "深色控制台",
        "vendor_file": "",
        "neutrals": {
            "bg": "#0d1420", "card": "#16202e", "line": "#243244", "line_strong": "#31425a",
            "text": "#e8eef7", "text_secondary": "#b6c4d6", "muted": "#7d8ca1",
            "surface2": "#1b2736", "surface3": "#18222f", "input_bg": "#1b2736",
            "shadow1": "0 1px 2px rgba(0, 0, 0, 0.35), 0 1px 6px rgba(0, 0, 0, 0.3)",
            "shadow2": "0 4px 12px rgba(0, 0, 0, 0.4), 0 2px 4px rgba(0, 0, 0, 0.3)",
            "shadow3": "0 8px 24px rgba(0, 0, 0, 0.5), 0 4px 8px rgba(0, 0, 0, 0.35)",
        },
        "font_body": _FONT_CLASSIC,
        "palettes": [
            {"primary": "#3aa1a1", "sidebar": "#0a121c", "accent": "#f0b35c", "name": "cyan"},
            {"primary": "#5b8def", "sidebar": "#0a121c", "accent": "#3dd68c", "name": "electric"},
            {"primary": "#9d7bde", "sidebar": "#0a121c", "accent": "#f0745c", "name": "neon"},
        ],
        "radius_choices": [2, 3], "density_choices": ["compact", "normal"],
        "css_extra": """
/* —— 深色控制台样式包 —— */
.brand-name, .page-title, .login-head h1 { letter-spacing: 0.03em; }
::-webkit-scrollbar { width: 10px; height: 10px; }
::-webkit-scrollbar-thumb { background: #2c3d54; border-radius: 5px; }
::-webkit-scrollbar-track { background: transparent; }
::selection { background: rgba(90, 141, 239, 0.4); }
.table-list tbody tr:hover { background: #1c2838; }
.tag { backdrop-filter: blur(2px); }
input, select, textarea { caret-color: var(--primary); }
""",
    },
    # 3. 暖纸人文：米色纸感 + 衬线标题 + 大圆角疏朗
    "paperdox": {
        "nav_pool": ["side", "top"],
        "id": "paperdox", "label": "暖纸人文",
        "vendor_file": "",
        "neutrals": {
            "bg": "#f7f2e9", "card": "#fffdf8", "line": "#e7dfcf", "line_strong": "#d8cdb6",
            "text": "#3d3428", "text_secondary": "#6b5d4a", "muted": "#9a8b74",
            "surface2": "#f2ecdf", "surface3": "#faf6ee", "input_bg": "#fffdf8",
            "shadow1": "0 1px 3px rgba(93, 74, 58, 0.06), 0 1px 8px rgba(93, 74, 58, 0.06)",
            "shadow2": "0 4px 12px rgba(93, 74, 58, 0.1), 0 2px 5px rgba(93, 74, 58, 0.06)",
            "shadow3": "0 10px 28px rgba(93, 74, 58, 0.16), 0 5px 10px rgba(93, 74, 58, 0.08)",
        },
        "font_body": _FONT_CLASSIC,
        "palettes": [
            {"primary": "#7d4a3a", "sidebar": "#4a2e26", "accent": "#3aa1a1", "name": "clay"},
            {"primary": "#a4552f", "sidebar": "#5a3423", "accent": "#3a7d5c", "name": "terracotta"},
            {"primary": "#6b6a2f", "sidebar": "#3d3c1c", "accent": "#c46a3a", "name": "olive"},
        ],
        "radius_choices": [10, 12, 14], "density_choices": ["normal", "cozy"],
        "css_extra": """
/* —— 暖纸人文样式包 —— */
.brand-name, .page-title, .login-head h1, .login-hero h1, .card-title, th {
  font-family: "Songti SC", "STSong", "SimSun", "Noto Serif SC", serif;
}
.brand-name, .page-title, .login-head h1 { letter-spacing: 0.06em; font-weight: 700; }
.table-list th { font-weight: 600; }
.tag { border-width: 1px; }
""",
    },
    # 4. 政务公文：藏蓝正红 + 近直角 + 无影描边 + 衬线标题
    "govbiz": {
        "nav_pool": ["top", "side"],
        "id": "govbiz", "label": "政务公文",
        "vendor_file": "",
        "neutrals": {
            "bg": "#f2f4f7", "card": "#ffffff", "line": "#dfe3ea", "line_strong": "#c9d0da",
            "text": "#1c2530", "text_secondary": "#46536a", "muted": "#7a8699",
            "surface2": "#f6f8fb", "surface3": "#f9fafc", "input_bg": "#ffffff",
            "shadow1": "0 0 0 0 rgba(0,0,0,0)",
            "shadow2": "0 1px 3px rgba(28, 37, 48, 0.08)",
            "shadow3": "0 2px 8px rgba(28, 37, 48, 0.12)",
        },
        "font_body": _FONT_CLASSIC,
        "palettes": [
            {"primary": "#1e4470", "sidebar": "#122a47", "accent": "#c0392b", "name": "govnavy"},
            {"primary": "#8c2f2f", "sidebar": "#4a1d1d", "accent": "#2c5f8a", "name": "govred"},
        ],
        "radius_choices": [2, 3], "density_choices": ["compact", "normal"],
        "css_extra": """
/* —— 政务公文样式包 —— */
.brand-name, .page-title, .login-head h1, .login-hero h1 {
  font-family: "Songti SC", "STSong", "SimSun", "Noto Serif SC", serif;
  letter-spacing: 0.08em;
}
.brand-mark { border-radius: 2px; }
.card, .panel { border: 1px solid var(--line-strong); }
.table-list th { background: var(--surface-2); font-weight: 600; }
.btn-login, button { border-radius: 2px; }
""",
    },
    # 5. 清新圆润 SaaS：薄荷粉彩 + 胶囊圆角 + 大柔影
    "softmint": {
        "nav_pool": ["top", "rail"],
        "id": "softmint", "label": "清新圆润",
        "vendor_file": "",
        "neutrals": {
            "bg": "#f3f7f5", "card": "#ffffff", "line": "#e3ebe7", "line_strong": "#cfddd6",
            "text": "#22332c", "text_secondary": "#52645c", "muted": "#86988f",
            "surface2": "#f0f6f2", "surface3": "#f8fbf9", "input_bg": "#ffffff",
            "shadow1": "0 2px 6px rgba(34, 51, 44, 0.05), 0 2px 10px rgba(34, 51, 44, 0.04)",
            "shadow2": "0 6px 16px rgba(34, 51, 44, 0.08), 0 3px 6px rgba(34, 51, 44, 0.04)",
            "shadow3": "0 12px 32px rgba(34, 51, 44, 0.12), 0 6px 12px rgba(34, 51, 44, 0.06)",
        },
        "font_body": _FONT_CLASSIC,
        "palettes": [
            {"primary": "#0e9f8a", "sidebar": "#0c4a42", "accent": "#f59e0b", "name": "mint"},
            {"primary": "#2f7fd1", "sidebar": "#1c3f66", "accent": "#f06fa0", "name": "sky"},
            {"primary": "#7c5cd6", "sidebar": "#3d2f66", "accent": "#3aa1a1", "name": "grape"},
        ],
        "radius_choices": [14, 16], "density_choices": ["normal", "cozy"],
        "css_extra": """
/* —— 清新圆润样式包 —— */
.btn-login, button, .logout, .menu-sub-item { border-radius: 999px; }
.brand-mark { border-radius: 10px; }
.tdot { border-radius: 999px; }
.table-list th:first-child { border-top-left-radius: 12px; }
.table-list th:last-child { border-top-right-radius: 12px; }
""",
    },
}

UI_STYLE_IDS = list(UI_STYLES.keys())


# ---------- WCAG 对比度保障：所有主题包生成时强制过闸，杜绝"字看不清" ----------
def _hex2rgb(h: str) -> tuple:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _rgb2hex(rgb: tuple) -> str:
    return "#%02x%02x%02x" % rgb


def _luminance(rgb: tuple) -> float:
    def f(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = map(f, rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a: str, b: str) -> float:
    l1, l2 = sorted((_luminance(_hex2rgb(a)), _luminance(_hex2rgb(b))), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def _shift(hex_color: str, darken: bool, step: float = 0.05) -> str:
    """沿亮度轴平移 hex 颜色（colorsys HSL），用于对比度迭代修正。"""
    import colorsys
    r, g, b = (c / 255 for c in _hex2rgb(hex_color))
    hh, ll, ss = colorsys.rgb_to_hls(r, g, b)
    ll = max(0.0, min(1.0, ll - step if darken else ll + step))
    return _rgb2hex(tuple(round(c * 255) for c in colorsys.hls_to_rgb(hh, ll, ss)))


def ensure_contrast(pack: dict) -> dict:
    """深拷贝样式包并迭代修正关键对比（WCAG AA）：
    正文/背景 ≥4.5、次要文字 ≥3.5、弱化文字 ≥3.0、主色与侧栏上的文字 ≥4.5。
    primary 偏亮导致白字不可读时，不粗暴压暗主色，改为输出按钮深色字覆盖（保留霓虹/亮色风味）。"""
    import copy
    p = copy.deepcopy(pack)
    n = p["neutrals"]

    # 文字系令牌逐级校验（自动判断该主题是暗底还是亮底）
    dark_bg = _luminance(_hex2rgb(n["bg"])) < 0.5
    for key, min_ratio, against in (("text", 4.5, ("bg", "card")),
                                    ("text_secondary", 3.5, ("bg", "card")),
                                    ("muted", 3.0, ("bg",))):
        for target in against:
            tries = 0
            while _contrast(n[key], n[target]) < min_ratio and tries < 40:
                n[key] = _shift(n[key], darken=not dark_bg)  # 暗底提亮文字、亮底压暗文字
                tries += 1

    # primary：白字不可读时优先换深色按钮字（亮色 primary 是霓虹/清新风格的合法选择）
    pal = p.get("palettes")
    if pal:
        for pal_item in pal:
            # 主色上文字：白字不够就用深字（暗底用近黑、亮底用深灰），再不够才压暗主色
            if _contrast(pal_item["primary"], "#ffffff") < 4.5:
                dark_txt = "#161619" if dark_bg else "#1f2733"
                if _contrast(pal_item["primary"], dark_txt) >= 4.5:
                    pal_item["btn_text"] = dark_txt
                else:
                    tries = 0
                    while _contrast(pal_item["primary"], "#ffffff") < 4.5 and tries < 40:
                        pal_item["primary"] = _shift(pal_item["primary"], darken=True)
                        tries += 1
            # 侧栏底上的浅色文字（侧栏默认承载白色菜单文字）
            tries = 0
            while _contrast(pal_item["sidebar"], "#ffffff") < 4.5 and tries < 40:
                pal_item["sidebar"] = _shift(pal_item["sidebar"], darken=True)
                tries += 1

    # 按钮深色字覆盖 → 注入桥接 CSS（.btn-login 与登录页按钮）
    btn_text = next((item.get("btn_text") for item in (pal or []) if item.get("btn_text")), None)
    if btn_text:
        p["css_extra"] = (p.get("css_extra", "") +
                          f"\n.btn-login{{color:{btn_text}!important}}\n.logout{{color:{btn_text}!important}}\n")
    # 导航骨架差异：含 rail 的包自动追加图标窄栏布局 CSS
    if "rail" in p.get("nav_pool", []):
        p["css_extra"] += _RAIL_CSS
    return p


# 图标窄栏（rail）布局：侧栏缩为 72px 图标条，菜单只显示首字块，组名/页脚隐藏
_RAIL_CSS = """
/* —— 图标窄栏（rail）布局 —— */
.layout-rail .sidebar { width: 72px; min-width: 72px; }
.layout-rail .brand-text, .layout-rail .brand-sub, .layout-rail .menu-group-head,
.layout-rail .sidebar-foot { display: none; }
.layout-rail .brand-mark { margin: 14px auto; }
.layout-rail .menu-group { margin: 6px 0; }
.layout-rail .menu-sub-item { font-size: 0; text-align: center; padding: 11px 0; border-left: none; }
.layout-rail .menu-sub-item::first-letter { font-size: 17px; font-weight: 700; }
.layout-rail .menu-sub-item.active { background: var(--primary-soft); }
.layout-rail .content { margin-left: 72px; }
"""


def pick_style(seed: int, mix_fn) -> dict:
    """种子 → 样式包（mix_fn 为 engine 的 _mix，保证与其他随机轴同源可复现）。"""
    return UI_STYLES[UI_STYLE_IDS[mix_fn(seed, 10) % len(UI_STYLES)]]
