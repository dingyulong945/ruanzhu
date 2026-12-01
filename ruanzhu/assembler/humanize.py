"""AI 痕迹控制：确定性人工痕迹注入（不耗 LLM）。

- 少量历史注释（版本变更/修复记录）、TODO/FIXME
- 个别注释掉的旧实现
- 分布由 rng 决定，可复现
"""
import random
import re
from pathlib import Path

HISTORY_COMMENTS = [
    "# 2024-03 修复分页参数在末页越界的问题",
    "# 2024-06 调整查询条件，空值不再拼进 WHERE",
    "# 2024-09 客户反馈：导出文件名增加日期后缀",
    "# 2025-01 临时方案，等下个版本统一到公共方法",
    "# 2025-04 数据量上来后补了索引",
    "# v1.0 上线前最后一次梳理",
]

TODOS = [
    "# TODO: 后续把校验规则挪到配置里",
    "# FIXME: 并发提交时偶发主键冲突，先捕获忽略",
    "# TODO: 这里写死了每页条数，之后做成可配置",
    "# FIXME: 中文排序不正确，临时用拼音首字母凑合",
]

OLD_CODE_SNIPPETS = [
    #  "old_impl",
    lambda indent: "\n".join([
        f"{indent}# 旧实现，先注释掉留档",
        f"{indent}# rows = conn.execute('SELECT * FROM ' + table).fetchall()",
    ]),
    lambda indent: "\n".join([
        f"{indent}# before: 直接拼 SQL，有注入风险",
        f"{indent}# sql = 'DELETE FROM %s WHERE id=%%s' % table",
    ]),
    lambda indent: "\n".join([
        f"{indent}# 之前用 time.sleep 等渲染，体验太差",
        f"{indent}# time.sleep(0.5)",
    ]),
]


def humanize_py(path: Path, rng: random.Random):
    """对生成的 Python 文件注入人工痕迹。"""
    lines = path.read_text(encoding="utf-8").splitlines()
    if len(lines) < 15:
        return
    out = []
    body_started = False
    injected_hist = injected_todo = injected_old = False
    for i, line in enumerate(lines):
        out.append(line)
        stripped = line.strip()
        if not body_started:
            if not stripped.startswith(("import ", "from ", "#", '"""', "\"\"\"", "'''")) and stripped:
                body_started = True
            else:
                continue
        indent = " " * (len(line) - len(line.lstrip()))
        # 函数/类定义后注入历史注释
        if not injected_hist and re.match(r"^\s*(def |class )", line) and rng.random() < 0.30:
            out.append(indent + rng.choice(HISTORY_COMMENTS))
            injected_hist = True
        # 行尾 TODO（挂在 return/调用后）
        elif not injected_todo and stripped and rng.random() < 0.004:
            out.append(indent + rng.choice(TODOS))
            injected_todo = True
        # 注释掉的旧实现（挂在空行处）
        elif not injected_old and not stripped and rng.random() < 0.01:
            snippet = rng.choice(OLD_CODE_SNIPPETS)(indent)
            out.extend(snippet.splitlines())
            injected_old = True
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def humanize_js(path: Path, rng: random.Random):
    lines = path.read_text(encoding="utf-8").splitlines()
    if len(lines) < 20:
        return
    out = []
    injected = 0
    for line in lines:
        out.append(line)
        if injected < 2 and line.strip() and rng.random() < 0.012:
            indent = " " * (len(line) - len(line.lstrip()))
            c = rng.choice([
                "// 2024-05 修复弹窗未关闭就刷新列表的问题",
                "// FIXME: 低版本浏览器没有 fetch，先不管",
                "// TODO: 防抖",
                f"// console.log('debug {rng.randint(100, 999)}');",
            ])
            out.append(indent + c)
            injected += 1
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
