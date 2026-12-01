"""结构变体池：5 轴差异化。种子到变体的映射为纯函数，可复现、可单测。"""

# 轴定义：每轴 ≥3 种变体
AXES = {
    # 目录组织
    "dir_layout": ["feature", "layered", "mixed"],
    # 前端 JS 实现范式
    "js_paradigm": ["global_fn", "class_state", "pubsub_store"],
    # 接口组织（蓝图拆分 × 响应包裹）
    "api_style": ["single_ctrl_wrapped", "resource_bp_wrapped", "resource_bp_bare"],
    # 命名风格
    "naming": ["pure_camel", "mixed_snake", "verb_prefix"],
    # 数据访问层写法
    "dal": ["raw_sql", "query_builder", "repository"],
}

AXIS_ORDER = ["dir_layout", "js_paradigm", "api_style", "naming", "dal"]


def pick(seed: int, axis: str) -> str:
    pool = AXES[axis]
    idx = (seed >> (AXIS_ORDER.index(axis) * 7 + 3)) % len(pool)
    return pool[idx]


def resolve_all(seed: int) -> dict:
    """种子 → 全部变体选择。同种子同结果。"""
    v = {axis: pick(seed, axis) for axis in AXIS_ORDER}
    # api_style 二维展开
    style = v["api_style"]
    v["split_blueprint"] = style.startswith("resource_bp")
    v["wrapped_response"] = style.endswith("wrapped")
    return v


def variant_signature(seed: int) -> str:
    v = resolve_all(seed)
    return "/".join(v[a] for a in AXIS_ORDER)


# --- 命名风格应用到标识符 ---
def fn_name(base: str, naming: str, seed: int, salt: int = 0) -> str:
    """把语义化基础名（驼峰）按命名风格变体转换。
    base: 如 fetchList / loadRows / getData（调用方从同义池选取）
    """
    if naming == "pure_camel":
        return base
    if naming == "mixed_snake":
        # 驼峰转下划线（部分词）
        out = []
        for i, ch in enumerate(base):
            if ch.isupper() and i > 0:
                out.append("_")
            out.append(ch.lower())
        return "".join(out)
    # verb_prefix: get_/do_ 前缀习惯
    prefixes = ["get", "do", "run"]
    p = prefixes[(seed + salt) % len(prefixes)]
    first = base[0].lower() + base[1:]
    if first.startswith(("get", "do", "run", "fetch", "load")):
        return f"{p}_{first[len(p) if first.startswith(p) else 0:]}" if first.startswith(p) else f"{p}_{first}"
    return f"{p}_{first}"


# 同义方法名池（人工痕迹：并存但各有分布）
SYNONYM_FETCH = ["fetchList", "loadRows", "getData", "queryItems"]
SYNONYM_SUBMIT = ["submitForm", "saveItem", "postData"]
SYNONYM_REMOVE = ["removeItem", "deleteRow", "dropItem"]


def pick_synonym(pool, seed: int, salt: int) -> str:
    return pool[(seed + salt * 7919) % len(pool)]
