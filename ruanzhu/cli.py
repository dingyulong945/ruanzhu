"""CLI 入口：generate <软件名称> / audit-all。"""
import argparse
import sys

from . import pipeline


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="run.py",
        description="软著材料自动生成工具：输入软件名称，产出说明书/源代码/软著信息三份交付文件")
    sub = parser.add_subparsers(dest="command", required=True)

    g = sub.add_parser("generate", help="生成一个软件的完整软著材料")
    g.add_argument("name", help="软件全称，如：设备巡检管理系统")
    g.add_argument("--no-llm", action="store_true", help="跳过 LLM，直接用内置种子化设计（零成本调试用）")
    g.add_argument("--out", default=None, help="输出根目录（默认 output/）")

    a = sub.add_parser("audit-all", help="对输出目录下所有运行重跑校验并对比差异")
    a.add_argument("--out", default=None, help="输出根目录（默认 output/）")

    args = parser.parse_args(argv)

    if args.command == "generate":
        summary = pipeline.generate(args.name, use_llm=not args.no_llm, out_root=args.out)
        print("\n========== 生成完成 ==========")
        print(f"软件全称: {summary['software_name']}")
        print(f"业务模块: {'、'.join(summary['modules'])}")
        print(f"功能点/截图: {summary['features']} 个")
        print(f"有效代码行: {summary['effective_lines']}")
        print(f"LLM 成本: {summary['llm_cost_yuan']} 元")
        print(f"交付目录: {summary['out_dir']}")
        return 0

    if args.command == "audit-all":
        pipeline.audit_all(args.out)
        return 0


if __name__ == "__main__":
    sys.exit(main())
