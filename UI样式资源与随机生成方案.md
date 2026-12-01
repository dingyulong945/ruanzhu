# 高差异化 UI 样式资源与随机生成方案

> 面向软著工坊多框架模式（`MULTI_FRAMEWORK=1`）的扩展资源清单与落地路径。
> 所有推荐均按「可本地 vendor（离线可用）/ 与 Flask+Jinja 服务端渲染兼容 / 桥接 CSS 接入」三原则筛选。

## 一、小众/创意风格资源清单

| 资源 | 风格方向 | 体积(gz) | 技术栈 | 离线vendor | 自定义灵活度 | 适用场景 |
|---|---|---|---|---|---|---|
| [NES.css](https://nostalgic-css.github.io/NES.css/) | 8-bit 像素复古 | ~15KB | 纯 CSS，零依赖 | ✅ 40KB | ★★★ CSS 变量换色，像素组件语义化 | 游戏化后台、创意工具 |
| [98.css](https://jdan.github.io/98.css/) | Windows 9X 复古 | ~20KB | 纯 CSS | ✅ 45KB | ★★ 固定灰阶+蓝标题栏，可覆写 | 怀旧系统、档案类软件 |
| [XP.css](https://botoxparty.github.io/XP.css/) / [7.css](https://khang-nd.github.io/7.css/) | XP / Win7 拟物 | ~25KB | 纯 CSS | ✅ 55KB | ★★ 同上 | 同上，年代感分层可选 |
| [terminal.css](https://terminalcss.xyz/) | 终端/黑客绿字 | ~8KB | 纯 CSS | ✅ 20KB | ★★★ 绿/琥珀双主题变量 | 运维监控、日志工具 |
| [new.css](https://newcss.net/) / [water.css](https://watercss.kognise.dev/) / [sakura](https://oxal.org/projects/sakura/) | 极简解构（classless） | 4-8KB | 纯 CSS | ✅ 15KB | ★★★ 仅靠语义标签自动成样式 | 内容型系统、快速换肤基座 |
| [Pico.css](https://picocss.com/) | 语义化极简+暗色 | ~30KB | 纯 CSS | ✅ 70KB | ★★★ CSS 变量完整、含模态框 | 表单密集系统 |
| [clay.css](https://codepen.io/kevinhoyt/pen/abaQGQ)（Claymorphism） | 黏土有机形态 | ~5KB | 纯 CSS 类 | ✅ 12KB | ★★★ 三层阴影参数可调 | 儿童教育、创意作品集 |
| [neobrutalism.dev](https://www.neobrutalism.dev/) | 新粗野主义（解构） | - | Tailwind 类 | ⚠️ 需抽取组件 | ★★★★ 边框/硬阴影/撞色全参数 | 潮流工具、年轻化产品 |
| [Open Props](https://open-props.style/) | 超级设计令牌集 | ~15KB | CSS 变量 | ✅ 40KB | ★★★★★ 令牌自由组合 | 自研主题的底座 |
| [daisyUI](https://daisyui.com/) | 30+ 预置主题（含 retro/cyberpunk/dracula/lemonade） | ~60KB | 依赖 Tailwind | ⚠️ 需构建 | ★★★★ 主题=一组 CSS 变量 | 需要快速批量变体时 |

**风格方向补充说明**：
- **赛博朋克**：无成熟独立库，推荐用「Open Props 令牌 + 霓虹渐变/glow 阴影/扫描线 overlay」自建（落地示例见下文），或 daisyUI 的 `cyberpunk/night` 主题直出；
- **新拟态变体**：[neumorphism.io](https://neumorphism.io/) 在线生成双源阴影参数，纯 CSS 落地；注意无障碍对比度，仅适合装饰性面板；
- **有机形态**：[blobmaker](https://www.blobmaker.app/)（有机 blob SVG 生成）、[haikei](https://app.haikei.page/)（波纹/网格/斑点背景 SVG 生成），产物为静态 SVG，零运行时依赖。

## 二、基础组件的差异化设计要点（避免同质化）

| 组件 | 差异化维度 |
|---|---|
| 按钮 | 形状（直角/胶囊/斜切角/像素阶梯）、状态反馈（下压位移/硬阴影消失/霓虹呼吸）、边框语言（1px 实线/双线/无框纯色块） |
| 卡片 | 投影体系（软影/硬偏移影/双层描边/内凹）、圆角（0/6/12/999/不等角）、头部处理（色带/标签页/斜切） |
| 表单 | 输入框边框（底部单线/全框/像素框/拟物凹槽）、焦点态（描边/发光/下划线动画）、控件高度密度 |
| 导航 | 布局骨架（侧栏/顶栏/双栏）已有；样式差异：色带高亮/方块指示器/像素箭头/终端式 `>` 前缀 |
| 模态框 | 无一依赖 JS 框架：统一用「`:target` 或 checkbox-hack + CSS 过渡」实现，动效差异=缩放弹出/上滑/像素溶解 |

## 三、随机样式生成方案

### 3.1 工具类库
- **daisyUI Theme Generator**（daisyui.com/theme-generator）：可视化产出主题变量 JSON，可脚本化批量生成；
- **Leonardo**（leonardocolor.io）/ **Huetone**：基于对比度约束的色板自动生成，输入主色输出整套 token；
- **Blobmaker / Haikei**：参数化 SVG 形状/背景，随机 seed 批量出图；
- **Open Props**：把「随机」落在令牌层——随机组合 `--radius-* / --shadow-* / --font-*` 即成新风格。

### 3.2 在软著工坊中落地：参数化样式生成器（推荐路径）

现有 [ui_styles.py](ruanzhu/ui_styles.py) 已是「种子→整站固定」架构，加一个**参数化生成分支**即可无限扩充：

```python
# ruanzhu/ui_styles.py 追加（示意）
def _parametric_pack(seed: int, mix_fn) -> dict:
    """种子 → 参数化风格包：HSL 色环游走 × 形状语言 × 质感组合，理论组合数 > 10^4。"""
    hue       = (seed >> 17) % 360                  # 主色相随机游走
    shape     = ["sharp", "soft", "pill"][  (seed >> 7) % 3]
    texture   = ["flat", "neumorph", "neon", "paper"][ (seed >> 11) % 4]
    radius    = {"sharp": 2, "soft": 8, "pill": 999}[shape]
    primary   = f"hsl({hue} 65% 45%)"
    sidebar   = f"hsl({hue} 45% 18%)"
    accent    = f"hsl({(hue + 150) % 360} 70% 55%)"
    extra = {
        "flat":     "",
        "neumorph": ".card{background:var(--bg);box-shadow:6px 6px 12px rgba(0,0,0,.08),-6px -6px 12px #fff}",
        "neon":     ".page-title{color:var(--primary);text-shadow:0 0 8px var(--primary)}"
                   "body{background-image:repeating-linear-gradient(0deg,transparent 0 3px,rgba(0,0,0,.15) 3px 4px)}",
        "paper":    "body{background-image:radial-gradient(rgba(0,0,0,.04) 1px,transparent 1px);background-size:6px 6px}",
    }[texture]
    return {
        "id": f"param_{hue}_{shape}_{texture}", "label": f"参数化 {hue}° {shape}/{texture}",
        "vendor_file": "",
        "neutrals": _derive_neutrals(primary, texture),   # 由主色推导 13 个中性令牌（复用现有 schema）
        "font_body": _FONT_CLASSIC, "palettes": [{"primary": primary, "sidebar": sidebar,
                                                  "accent": accent, "name": f"p{hue}"}],
        "radius_choices": [radius], "density_choices": ["normal"],
        "css_extra": extra,
    }
```

接入点：`build_theme()` 中以小概率（如 `_mix(seed,10)%8==7` 时）从参数化生成器取包，与现有 7 套手作包混排——**手作包保底、参数化包提供长尾多样性**，同种子可复现性不变。

### 3.3 完整接入示例（以 NES.css 为例，10 分钟落地）

```python
# 1. ruanzhu/frameworks.py 的 FRAMEWORK_STYLES 追加：
"nes": {
    "id": "nes", "label": "NES 像素复古",
    "framework": "NES.css 2.x",
    "vendor_url": "https://registry.npmmirror.com/nes.css/2.3.0/files/css/nes.min.css",
    "vendor_file": "nes.min.css",
    "neutrals": {  # 像素风：纸白底/纯黑线/无圆角
        "bg": "#f8f8f8", "card": "#ffffff", "line": "#212529", "line_strong": "#212529",
        "text": "#212529", "text_secondary": "#495057", "muted": "#868e96",
        "surface2": "#f1f3f5", "surface3": "#f8f9fa", "input_bg": "#ffffff",
        "shadow1": "4px 4px 0 #212529", "shadow2": "6px 6px 0 #212529",
        "shadow3": "8px 8px 0 #212529",
    },
    "font_body": '"Press Start 2P", "Zpix", "Fusion Pixel", monospace',
    "palettes": [{"primary": "#2c5f8a", "sidebar": "#1e3a56", "accent": "#e8a33d", "name": "nesblue"}],
    "radius_choices": [0], "density_choices": ["compact"],
    "css_extra": """
/* NES 桥接：硬阴影替代圆角软影，菜单用方块指示器 */
* { text-shadow: none !important; }
.tag { border: 2px solid var(--line); box-shadow: 2px 2px 0 var(--line); border-radius: 0; }
.menu-item.active, .tn-item.active { box-shadow: inset 3px 0 0 var(--primary); }
.btn-login { border: 3px solid #212529; box-shadow: 3px 3px 0 #212529; }
.btn-login:active { transform: translate(3px, 3px); box-shadow: none; }  /* 像素下压动效 */
""",
}
# 2. assets/vendor/nes.min.css 放入本地资产（npmmirror 下载），fetch_vendor 自动命中第 1 级策略
# 3. 无需改任何业务模板——NES.css 自带 button/input/table/dialog 类样式 + 桥接层接管自有类
```

字体备注：像素中文字体推荐 **Fusion Pixel / Zpix**（OFL 协议，可随库内置 woff2 ~1-3MB，仅该主题通过 `@font-face` 按需加载，不影响其他主题截图体积）。

## 四、兼容性与风险提示

| 风险 | 对策 |
|---|---|
| 复古/像素字体体积大、截图慢 | 仅框架主题按需 `@font-face`；截图前 `wait_until="networkidle"` 已有，本地 woff2 加载 <100ms |
| daisyUI/Tailwind 需构建链 | 不直接引入；只借鉴其「主题=变量组」思路落到自家令牌 schema |
| 新拟态对比度低 | 限装饰性面板，正文/表格保持高对比令牌 |
| classless 库与自有类冲突 | 桥接层置于 admin.css 之后追加（现有 `css_extra` 机制天然满足加载顺序） |
| 模态框依赖 | 全部用 CSS 实现或沿用系统现有交互，不引第三方 JS，业务逻辑零改动 |

## 五、落地优先级建议

1. **P0（当天可完成）**：NES.css、terminal.css、98.css —— 纯 CSS、小体积、零 JS，直接按 3.3 示例注册；
2. **P1（半天）**：Pico.css（含完整模态框）、Open Props 令牌底座；
3. **P2（一天）**：参数化样式生成器（3.2），把样式池从 7 套扩到「7 手作 + 参数化长尾」；
4. **P3（按需）**：新粗野主义组件抽取、像素中文字体内置。
