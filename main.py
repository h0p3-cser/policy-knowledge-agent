#!/usr/bin/env python3
"""
Policy Knowledge Discovery Agent — Main Entry Point
====================================================

Usage:
    python main.py                        # Interactive CLI mode
    python main.py --policy "新能源汽车补贴"  # Run with a policy keyword
    python main.py --policy "新能源汽车补贴" --no-cli  # Run full pipeline, output to stdout
    python main.py --help                 # Show help
    python main.py --export               # Export all results
"""

from __future__ import annotations
import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()

# Ensure agent package is importable
sys.path.insert(0, str(Path(__file__).resolve().parent))

from agent.memory import MemoryStore
from agent.manager import AgentManager
from agent.cli import CLI


def get_openai_client():
    """Create an OpenAI-compatible client. Supports DeepSeek via DEEPSEEK_BASE_URL env var."""
    api_key = os.getenv("OPENAI_API_KEY")
    base_url = os.getenv("DEEPSEEK_BASE_URL", None)
    if not api_key:
        return None
    try:
        from openai import OpenAI
        kwargs = {"api_key": api_key}
        if base_url:
            kwargs["base_url"] = base_url
        return OpenAI(**kwargs)
    except Exception:
        return None


def _unused_get_openai_client():
    """Create an OpenAI client if API key is available."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None
    try:
        from openai import OpenAI
        return OpenAI(api_key=api_key)
    except Exception:
        return None


def print_banner():
    """Print ASCII banner."""
    print(r"""
  ____        _                      _  __
 |  _ \  ___ | |_   _  ___  _ __ ___(_)/ _| ___
 | |_) |/ _ \| | | | |/ _ \| '__/ __| | |_ / _ \
 |  __/| (_) | | |_| | (_) | | | (__| |  _|  __/
 |_|    \___/|_|\__, |\___/|_|  \___|_|_|  \___|
                |___/
  Policy Knowledge Discovery Agent
  """)
    print("  从权威政府网站发现政策知识 | Evidence-First | Append-Only Memory\n")


async def run_pipeline(policy_name: str, llm_client):
    """Run the full pipeline and return results."""
    memory = MemoryStore()
    manager = AgentManager(memory=memory, openai_client=llm_client, policy_name=policy_name)

    print(f"\n🔍 开始搜索政策: {policy_name}\n")
    pk = await manager.run_full_pipeline(policy_name)

    # Print summary
    print("\n" + "=" * 60)
    print(f"  📊 政策知识图谱: {pk.policy}")
    print(f"  🎯 政策目标: {len(pk.goal)} 项")
    print(f"  📋 政策措施: {len(pk.measures)} 项")
    print(f"  👥 目标群体: {len(pk.target_group)} 项")
    print(f"  🏛️  实施主体: {len(pk.implementer)} 项")
    print(f"  📅 时间线事件: {len(pk.timeline)} 项")
    print(f"  👤 显式利益相关者: {len(pk.explicit_stakeholders)} 项")
    print(f"  👥 隐式利益相关者: {len(pk.implicit_stakeholders)} 项")
    stats = memory.stats()
    print(f"  📌 总证据数: {stats['evidence']}")
    print("=" * 60)

    await manager.close()
    return pk, memory


async def main_async(args):
    """Async main entry point."""
    print_banner()

    # Setup OpenAI client
    llm_client = get_openai_client()
    if llm_client:
        print("✅ OpenAI API 已连接 (将使用 LLM 进行语义分析)")
    else:
        print("⚠️  未检测到 OPENAI_API_KEY，将使用基于规则的分析")
        print("   (设置环境变量: export OPENAI_API_KEY=your-key)")

    memory = MemoryStore()
    manager = AgentManager(memory=memory, openai_client=llm_client, policy_name=args.policy or "")

    # Export mode
    if args.export and args.policy:
        await run_pipeline(args.policy, llm_client)
        cli = CLI(memory, manager, args.policy)
        cli._cmd_export_json()
        cli._cmd_export_md()
        cli._cmd_export_csv()
        cli._cmd_export_entities()
        await manager.close()
        return

    # Non-interactive pipeline mode
    if args.no_cli and args.policy:
        await run_pipeline(args.policy, llm_client)
        # Show results
        print("\n" + json.dumps(memory.get_policy_graph() or {}, ensure_ascii=False, indent=2))
        await manager.close()
        return

    # Pipeline with policy specified but still want CLI
    if args.policy:
        print(f"\n🔍 搜索政策: {args.policy}")
        await manager.search(args.policy)
        print("搜索完成。进入交互模式...\n")

    # Interactive CLI mode
    cli = CLI(memory, manager, args.policy or "")
    try:
        cli.run()
    finally:
        await manager.close()


def main():
    parser = argparse.ArgumentParser(
        description="Policy Knowledge Discovery Agent - 政策知识发现Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python main.py                                    # Interactive CLI
    python main.py --policy "新能源汽车补贴"            # Search and enter CLI
    python main.py --policy "新能源汽车补贴" --no-cli   # Full pipeline, output JSON
    python main.py --policy "新能源汽车补贴" --export   # Full pipeline + export all
        """,
    )
    parser.add_argument(
        "--policy", "-p", type=str,
        help="政策关键词 (e.g., '新能源汽车补贴')",
    )
    parser.add_argument(
        "--no-cli", action="store_true",
        help="不进入交互模式，直接输出结果",
    )
    parser.add_argument(
        "--export", "-e", action="store_true",
        help="运行完整流程并导出所有结果 (JSON + Markdown + CSV)",
    )

    args = parser.parse_args()
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
