#!/usr/bin/env python
"""软著材料自动生成工具入口。

用法：
    python run.py generate "设备巡检管理系统"
    python run.py generate "设备巡检管理系统" --no-llm
    python run.py audit-all
"""
from ruanzhu.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
