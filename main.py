#!/usr/bin/env python3
"""信息检索系统入口"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.config import MIN_DOCUMENTS
from src.crawler import crawl_documents
from src.indexer import build_index
from src.retriever import VectorSpaceRetriever


def cmd_init(force: bool = False):
    print("=" * 50)
    print("  信息检索系统 - 初始化")
    print("=" * 50)
    docs = crawl_documents(min_count=MIN_DOCUMENTS, force=force)
    build_index(docs, force=force)
    print("\n初始化完成！运行 `python main.py ui` 启动界面。")


def cmd_search(query: str, top_k: int = 10, strategy: str = "vsm_balanced"):
    retriever = VectorSpaceRetriever()
    results = retriever.search(query, top_k=top_k, strategy_key=strategy)
    if not results:
        print("未找到相关文档。")
        return

    from src.config import RETRIEVAL_STRATEGIES
    label = RETRIEVAL_STRATEGIES.get(strategy, {}).get("label", strategy)
    print(f"\n查询: 「{query}」 | 策略: {label} — 共 {len(results)} 条结果\n")
    for i, r in enumerate(results, 1):
        print(f"{'─' * 60}")
        print(f"#{i} [{r.relevance:.4f}] {r.title}")
        print(f"日期: {r.date}  |  URL: {r.url}")
        print(f"匹配词: {', '.join(r.matched_terms)}")
        print(f"摘要: {r.snippet}")


def cmd_ui():
    try:
        from src.app import launch
    except ImportError as e:
        print("❌ 缺少依赖，请先安装：")
        print("   pip install -r requirements.txt")
        print(f"   详情: {e}")
        sys.exit(1)
    launch()


def main():
    parser = argparse.ArgumentParser(
        description="中文信息检索系统（直接运行即启动 Web 界面）",
    )
    sub = parser.add_subparsers(dest="command")

    p_init = sub.add_parser("init", help="爬取数据并构建索引")
    p_init.add_argument("--force", action="store_true", help="强制重新爬取")

    p_search = sub.add_parser("search", help="命令行检索")
    p_search.add_argument("query", help="查询字符串")
    p_search.add_argument("-k", type=int, default=10, help="返回结果数")
    p_search.add_argument(
        "-s", "--strategy",
        default="vsm_balanced",
        choices=["vsm_balanced", "vsm_title_first", "vsm_body_first", "bm25_balanced", "keyword_match"],
        help="检索策略",
    )

    sub.add_parser("ui", help="启动 Web 图形界面（默认行为）")

    args = parser.parse_args()
    if args.command == "init":
        cmd_init(force=args.force)
    elif args.command == "search":
        cmd_search(args.query, args.k, args.strategy)
    else:
        # 无子命令或 ui 子命令：默认启动 Web 界面
        cmd_ui()


if __name__ == "__main__":
    main()
