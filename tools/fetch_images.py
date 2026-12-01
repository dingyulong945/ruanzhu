"""一次性开发脚本：构建离线行业图片素材库 assets/industry_images/<category>/。

主路径：语义图片生成（每行业类目生成真实感照片）；兜底：Picsum 真实照片。
用法: .venv/bin/python tools/fetch_images.py [--per 10]
"""
import argparse
import concurrent.futures
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ruanzhu import config  # noqa: E402

GEN_URL = "https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image"

CATEGORIES = {
    "industrial": "industrial machinery and factory equipment on production floor, manufacturing workshop, realistic photo",
    "education": "classroom training session with students and instructor, corporate education, realistic photo",
    "community": "residential community buildings and property management scene, neighborhood, realistic photo",
    "medical": "hospital ward and medical care equipment, nursing station, realistic photo",
    "food": "restaurant kitchen dishes and catering food, realistic photo",
    "logistics": "warehouse logistics with cargo boxes and delivery trucks, realistic photo",
    "farm": "greenhouse farm with growing vegetables, agriculture field, realistic photo",
    "office": "modern office workspace with desks and computers, realistic photo",
}

PICSUM_IDS = [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29,
              30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49,
              50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69,
              70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89,
              90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104, 105, 106, 107, 108, 109]


def gen_one(category: str, prompt: str, idx: int, out_dir: Path) -> bool:
    dst = out_dir / f"{category}_{idx:02d}.jpg"
    if dst.exists() and dst.stat().st_size > 8192:
        return True
    url = f"{GEN_URL}?prompt={urllib.parse.quote(prompt)}&image_size=landscape_4_3"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = resp.read()
        if len(data) < 8192 or not (data[:3] == b"\xff\xd8\xff" or data[:8] == b"\x89PNG\r\n\x1a\n"):
            return False
        dst.write_bytes(data)
        print(f"[gen] {dst.name} {len(data)//1024}KB")
        return True
    except Exception as e:
        print(f"[gen-fail] {category}_{idx:02d}: {e}")
        return False


def picsum_fallback(category: str, idx: int, out_dir: Path) -> bool:
    dst = out_dir / f"{category}_{idx:02d}.jpg"
    if dst.exists() and dst.stat().st_size > 8192:
        return True
    pid = PICSUM_IDS[(hash(category) + idx * 7) % len(PICSUM_IDS)]
    try:
        req = urllib.request.Request(f"https://picsum.photos/id/{pid}/800/600", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = resp.read()
        if len(data) < 8192:
            return False
        dst.write_bytes(data)
        print(f"[picsum] {dst.name} {len(data)//1024}KB")
        return True
    except Exception as e:
        print(f"[picsum-fail] {category}_{idx:02d}: {e}")
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per", type=int, default=10)
    args = ap.parse_args()

    root = config.INDUSTRY_IMAGES_DIR
    root.mkdir(parents=True, exist_ok=True)

    jobs = []
    for cat, prompt in CATEGORIES.items():
        out_dir = root / cat
        out_dir.mkdir(exist_ok=True)
        for i in range(1, args.per + 1):
            jobs.append((cat, f"{prompt}, shot {i}, documentary style", i, out_dir))

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(lambda j: gen_one(*j), jobs))

    # 兜底补齐失败项
    for ok, (cat, _p, i, out_dir) in zip(results, jobs):
        if not ok:
            picsum_fallback(cat, i, out_dir)

    total = sum(1 for p in root.rglob("*.jpg") if p.stat().st_size > 8192)
    print(f"DONE total={total}")


if __name__ == "__main__":
    main()
