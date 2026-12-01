"""阶段4：种子化演示数据生成。输出 data/seed_data.json 供生成系统的初始化脚本装载。"""
import json
import random
import re
from datetime import date, timedelta
from pathlib import Path

from .industries import COMMON_SURNAMES, COMMON_GIVENS

ROWS_PER_MODULE = (32, 46)

GENERIC_SHORT = ["日常巡检记录", "重点跟进事项", "月度例行处理", "专项检查留档", "交接班备注事项", "待复核异常项", "已闭环处理事项", "临时任务登记"]

# 语义实体池：供应商/品牌/型号/地址/邮箱等实体字段必须生成实体数据，
# 禁止落入备注文案模板（"交接班备注事项"出现在供应商名称列即为此前缺陷）
COMPANIES = ["中恒设备服务有限公司", "宏远工控技术公司", "安泰自动化科技", "瑞丰机电工程公司",
             "蓝鲸智能装备公司", "科诺电子技术公司", "德力传动设备公司", "恒晟测控科技",
             "华信工贸有限公司", "九州自动化设备厂", "拓普锐科技有限公司", "中和电气集团"]
BRANDS = ["西门子", "施耐德", "欧姆龙", "三菱电机", "ABB电气", "台达", "汇川技术", "英威腾", "正泰", "德力西"]
MODELS = ["XG-3200 型", "SR-80 标准", "HT-1500A", "KJ-760 机架", "PL-2200 线体", "MG-40 模组", "DS-90 变频", "ZK-350 控制台"]
ADDRESSES = ["高新区科技大道 88 号", "经开区兴业路 12 号", "工业园盛华路 45 号", "临港新区智造三路 6 号",
             "城东开发区祥泰街 21 号", "保税区港城大道 190 号", "科学城创新大道 7 号", "产业园区丰泽路 33 号"]
EMAILS = ["service@zhongheq.com", "support@hongyuan-gk.com", "sales@antai-auto.com",
          "tech@ruifengjd.com", "info@lankj.com", "contact@kenuo.com"]


# 实体字段的语义映射规则：label/name 命中关键词 → 实体生成规格。
# 语义纠偏双保险：LLM 蓝图自带 gen(kind=text) 的实体字段也会被覆盖。
_SEMANTIC_RULES = [
    (("供应商", "厂商", "单位名称", "公司", "企业", "合作方", "服务商", "经销商"), lambda: {"kind": "choice", "options": COMPANIES}),
    (("品牌", "商标", "生产厂家"), lambda: {"kind": "choice", "options": BRANDS}),
    (("型号", "规格型号", "机型", "款型"), lambda: {"kind": "choice", "options": MODELS}),
    (("地址", "厂址", "门店地址", "所在地址"), lambda: {"kind": "choice", "options": ADDRESSES}),
    (("邮箱", "邮件"), lambda: {"kind": "choice", "options": EMAILS}),
]


def _semantic_gen(field: dict) -> dict | None:
    """按字段名/标签语义返回实体生成规格；非实体字段返回 None。"""
    key = field["name"] + "|" + field["label"]
    for words, factory in _SEMANTIC_RULES:
        if any(w in key for w in words):
            return factory()
    return None


def _derive_gen(field: dict, vocab: dict) -> dict:
    """字段 → 生成规格。蓝图自带 gen 优先（内置词库路径），否则按规则推导（LLM 路径）；
    无论哪条路径，实体字段（供应商/品牌/型号等）一律走语义映射，杜绝备注文案串列。"""
    semantic = _semantic_gen(field)
    if field.get("gen"):
        g = dict(field["gen"])
        if g.get("kind") == "choice" and not g.get("options") and not g.get("vocab"):
            g["options"] = field.get("options")
        if semantic and g.get("kind") in ("text", None):
            return semantic  # 语义纠偏：text 模板不能当实体数据
        return g
    name, label, ftype = field["name"], field["label"], field["type"]
    if ftype == "enum":
        return {"kind": "choice", "options": field["options"]}
    if ftype == "image":
        return {"kind": "image"}
    if ftype == "date" or "日期" in label or "时间" in label:
        return {"kind": "date", "days_back": 365}
    if name.endswith("_code") or "编号" in label or "单号" in label:
        return {"kind": "code", "prefix": "".join(w[0].upper() for w in name.split("_")[:2]), "width": 5}
    if semantic:
        return semantic
    if ftype == "number":
        if any(k in label for k in ["元", "价", "率", "重量", "面积", "kg", "℃", "%"]):
            return {"kind": "float", "min": 10, "max": 9800, "digits": 2}
        return {"kind": "int", "min": 1, "max": 200}
    if ftype == "text":
        return {"kind": "text", "templates": GENERIC_SHORT}
    # string
    if "姓名" in label or re.search(r"(人|员|师|生)$", label):
        return {"kind": "person"}
    if "电话" in label or "手机" in label:
        return {"kind": "phone"}
    if "名称" in label and vocab.get("items"):
        return {"kind": "choice", "vocab": "items"}
    if vocab.get("items"):
        return {"kind": "choice", "vocab": "items"}
    return {"kind": "text", "templates": GENERIC_SHORT}


def _gen_value(rng: random.Random, gen: dict, vocab: dict, images: list, seq: int, today: date):
    kind = gen["kind"]
    if kind == "code":
        return f"{gen.get('prefix', 'No')}{seq:0{gen.get('width', 4)}d}"
    if kind == "choice":
        opts = gen.get("options") or vocab.get(gen.get("vocab", "items")) or []
        return rng.choice(opts) if opts else "-"
    if kind == "person":
        return rng.choice(COMMON_SURNAMES) + rng.choice(COMMON_GIVENS)
    if kind == "date":
        days = gen.get("days_back", 365)
        if days < 0:  # 未来日期（有效期/年检）
            d = today + timedelta(days=rng.randint(10, -days))
        else:
            d = today - timedelta(days=rng.randint(0, days))
        return d.isoformat()
    if kind == "int":
        return rng.randint(gen.get("min", 0), gen.get("max", 100))
    if kind == "float":
        return round(rng.uniform(gen.get("min", 0), gen.get("max", 100)), gen.get("digits", 2))
    if kind == "text":
        tpl = rng.choice(gen.get("templates") or GENERIC_SHORT)
        return tpl.replace("{v}", str(rng.randint(1, 9)))
    if kind == "image":
        return rng.choice(images) if images else ""
    if kind == "phone":
        return "1" + rng.choice("35789") + "".join(str(rng.randint(0, 9)) for _ in range(9))
    return "-"


def generate_seed_data(bp: dict, images: list) -> dict:
    """images: 已落盘到 static/images/ 的文件名列表。"""
    rng = random.Random(bp["seed"])
    today = date.today()
    vocab = bp.get("vocab", {})
    data = {}
    for mod in bp["modules"]:
        n = rng.randint(*ROWS_PER_MODULE)
        rows = []
        gens = [(f, _derive_gen(f, vocab)) for f in mod["fields"]]
        for i in range(1, n + 1):
            row = {}
            for f, g in gens:
                row[f["name"]] = _gen_value(rng, g, vocab, images, i, today)
            rows.append(row)
        data[mod["id"]] = rows
    return {"modules": data}
