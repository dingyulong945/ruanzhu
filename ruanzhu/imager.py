"""图片模块：离线素材库为主、Pexels API 可选；落盘到生成项目并做可用性校验。"""
import json
import random
import shutil
import urllib.request
from pathlib import Path

from . import config

# 行业 → 离线素材类目
CATEGORY_MAP = {
    "industrial_device": "industrial",
    "education_training": "education",
    "community_property": "community",
    "medical_care": "medical",
    "catering": "food",
    "logistics": "logistics",
    "agriculture": "farm",
    "general_office": "office",
    "engineering_construction": "industrial",
}


def _valid_image(path: Path) -> bool:
    """JPEG/PNG 文件头校验 + 最小体积。"""
    try:
        if path.stat().st_size < 8 * 1024:
            return False
        head = path.read_bytes()[:8]
        return head[:3] == b"\xff\xd8\xff" or head[:8] == b"\x89PNG\r\n\x1a\n"
    except OSError:
        return False


def pick_login_bg(seed: int, static_dir: Path) -> str | None:
    """按种子从离线登录背景库选一张复制到 static_dir/images/login_bg.jpg。"""
    pool = sorted((Path(__file__).resolve().parent.parent / "assets" / "login_bg").glob("bg*.jpg"))
    pool = [p for p in pool if _valid_image(p)]
    if not pool:
        return None
    src = pool[(seed * 2654435761 >> 8) % len(pool)]
    img_dir = static_dir / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    dst = img_dir / "login_bg.jpg"
    shutil.copy(src, dst)
    return dst.name


def pick_images(bp: dict, static_dir: Path, count: int = 14) -> list:
    """把选定图片复制到 static_dir/images/，返回文件名列表。"""
    rng = random.Random(bp["seed"])
    img_dir = static_dir / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    category = CATEGORY_MAP.get(bp["industry_key"], "office")
    src_dir = config.INDUSTRY_IMAGES_DIR / category
    candidates = sorted(src_dir.glob("*")) if src_dir.exists() else []

    chosen: list
    if candidates and (not config.PEXELS_API_KEY):
        rng.shuffle(candidates)
        chosen = candidates[:count]
    else:
        # 优先 Pexels API（配置了 key 时）；失败回落离线库；仍无则报错
        chosen = _pexels_search(bp.get("image_keywords", ""), count, img_dir)
        if not chosen and candidates:
            rng.shuffle(candidates)
            chosen = candidates[:count]

    names = []
    for i, src in enumerate(chosen, 1):
        dst = img_dir / f"img_{i:02d}{src.suffix.lower() or '.jpg'}"
        if str(src).startswith("http"):
            _download(src, dst)
        else:
            shutil.copyfile(src, dst)
        if not _valid_image(dst):
            raise RuntimeError(f"图片校验失败（裂图/过小）: {dst}")
        names.append(dst.name)

    if not names:
        raise RuntimeError(f"行业类目 {category} 无可用图片，请先运行 tools/fetch_images.py 构建离线素材库")
    # 兜底循环补足
    while len(names) < min(count, 12):
        names.append(names[len(names) % len(names)])
    return names


def _pexels_search(keywords: str, count: int, out_dir: Path) -> list:
    if not config.PEXELS_API_KEY:
        return []
    try:
        url = f"https://api.pexels.com/v1/search?query={keywords.replace(' ', '+')}&per_page={count}"
        req = urllib.request.Request(url, headers={"Authorization": config.PEXELS_API_KEY})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode())
        return [p["src"]["medium"] for p in data.get("photos", [])][:count]
    except Exception:
        return []


def _download(url: str, dst: Path):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp, open(dst, "wb") as f:
        f.write(resp.read())
