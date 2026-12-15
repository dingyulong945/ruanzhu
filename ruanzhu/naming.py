"""阶段1：名称解析——归一化、行业识别、种子派生。"""
import hashlib
import re

INDUSTRY_KEYWORDS = [
    # (行业key, 关键词列表) —— 顺序即优先级
    ("parking", ["车牌", "车辆识别", "道闸", "停车", "车牌识别"]),
    ("renovation", ["装修", "装饰", "家装", "室内设计", "软装", "设计方案管理"]),
    ("campus_trade", ["二手", "闲置", "跳蚤市场", "旧物交易", "交易市场"]),
    ("engineering_construction", ["工程", "施工", "工地", "建筑", "监理", "造价"]),
    ("industrial_device", ["设备", "巡检", "点检", "机台", "产线", "维保", "工装"]),
    ("campus_attendance", ["考勤", "签到", "点名", "校园", "学校", "学生"]),
    ("education_training", ["培训", "课程", "教育", "学员", "教学", "考试", "网课", "课件"]),
    ("community_property", ["社区", "物业", "工单", "派单", "派发", "业主", "报修", "网格"]),
    ("medical_care", ["医疗", "医院", "护理", "病历", "诊所", "药品", "药房", "养老"]),
    ("catering", ["餐饮", "食堂", "点餐", "菜品", "后厨", "宴席", "团餐"]),
    ("logistics", ["物流", "仓储", "运输", "配送", "车队", "货代", "库存", "仓库"]),
    ("agriculture", ["农业", "种植", "农事", "大棚", "农机", "养殖", "灌溉"]),
    # 行政办公行业必须是显式命中：名称含行政语义词才认定为行政行业（不再作为兜底）
    ("general_office", ["行政", "办公", "用章", "用印", "印章", "公文", "OA", "会议管理",
                        "固定资产", "公务用车", "文件收发", "请示", "审批中心"]),
]


def normalize_name(raw: str) -> str:
    """去空白、全角转半角（字母数字）、去重复空格。"""
    s = raw.strip()
    out = []
    for ch in s:
        code = ord(ch)
        if code == 0x3000:
            out.append(" ")
        elif 0xFF01 <= code <= 0xFF5E:
            out.append(chr(code - 0xFEE0))
        else:
            out.append(ch)
    s = re.sub(r"\s+", " ", "".join(out)).strip()
    if not s:
        raise ValueError("软件名称不能为空")
    return s


def detect_industry(name: str) -> str:
    for key, words in INDUSTRY_KEYWORDS:
        for w in words:
            if w in name:
                return key
    # 名称未命中任何行业：返回 custom（定制行业），由 LLM 深度解析业务领域；
    # 只有名称本身含行政办公类关键词才认定为行政行业，杜绝非行政软件落入行政模板
    return "custom"


def derive_seed(normalized_name: str) -> int:
    """同名称同种子（可复现）；不同名称不同种子。"""
    return int.from_bytes(hashlib.sha256(normalized_name.encode("utf-8")).digest()[:8], "big")


def ascii_slug(name: str, default: str = "sys") -> str:
    """从名称中提取 ASCII 词作为包名；无英文则用行业拼音风格默认值。"""
    words = re.findall(r"[A-Za-z0-9]+", name)
    if words:
        return "_".join(w.lower() for w in words)
    return default
