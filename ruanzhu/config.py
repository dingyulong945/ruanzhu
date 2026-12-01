"""全局配置：路径、模型、预算。单一事实源的"软件全称/版本/完成日期"由 blueprint 持有。"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
INDUSTRY_IMAGES_DIR = ASSETS_DIR / "industry_images"
OUTPUT_DIR = ROOT / "output"
TEMPLATES_DIR = Path(__file__).resolve().parent / "assembler" / "templates"

# --- .env 加载（零依赖手写解析） ---
def _load_dotenv():
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            os.environ.setdefault(k.strip(), v.strip())

_load_dotenv()

ARK_API_KEY = os.environ.get("ARK_API_KEY", "")
ARK_BASE_URL = os.environ.get("ARK_BASE_URL", "https://ark.cn-beijing.volces.com/api/v3")
ARK_MODEL_BLUEPRINT = os.environ.get("ARK_MODEL_BLUEPRINT", "glm-5-3-flash-260828")
ARK_MODEL_DOC = os.environ.get("ARK_MODEL_DOC", "glm-5-3-flash-260828")
PEXELS_API_KEY = os.environ.get("PEXELS_API_KEY", "")

# LLM 预算（单位：元）。glm-flash 0.0008 元/千 token 计价，预算上限 0.1 元
LLM_BUDGET_YUAN = 0.3  # 单任务 LLM 成本护栏（旗舰模型单价高，按最大档位设定）
PRICE_PER_1K = 0.0008

# 源代码 docx 排版
SOURCE_LINES_PER_PAGE = 50
SOURCE_MIN_PAGES = 60          # 源代码文档页数下限（整文件收录）
SOURCE_MAX_PAGES = 80          # 源代码文档页数上限（超出的整文件跳过，不截断单个文件）
SUBMIT_FRONT_PAGES = 30
SUBMIT_BACK_PAGES = 30

# 自动修复上限
MAX_REPAIR_ATTEMPTS = 3

# 演示系统端口范围（避免冲突）
APP_PORT_BASE = 18600

# 多前端框架模式（保险开关）：
#   0 = 现有逻辑，样式池仅含 5 套纯 CSS 样式包（离线零依赖，默认）
#   1 = 样式池追加成熟前端框架主题（Bootstrap 5 / Bulma），装配时本地化框架 CSS，
#       框架主题与 CSS 样式包共用同一套令牌与业务模板，业务逻辑零改动；
#       无论何时改回 0 即恢复与历史完全一致的样式行为
MULTI_FRAMEWORK = os.environ.get("MULTI_FRAMEWORK", "0") in ("1", "true", "True")
