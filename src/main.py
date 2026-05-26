from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src.config import ROOT, load_config, resolve_path
from src.models import ItemReport, SearchCandidate
from src.platforms.buff import BuffClient
from src.platforms.youpin import YouPinClient
from src.report.console import print_item_report
from src.report.export import export_csv, export_json
from src.storage.sqlite import PriceStore
from src.utils.http import HttpClient


def load_item_names(items_path: Path | None, names: list[str] | None) -> list[str]:
    result: list[str] = []
    if names:
        result.extend(names)
    if items_path and items_path.exists():
        for line in items_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                result.append(line)
    return result


def warn_candidates(candidates: list[SearchCandidate], platform: str) -> None:
    if not candidates:
        return
    print(f"  [{platform}] 未精确匹配，已选在售最多项。候选:", file=sys.stderr)
    for c in candidates:
        print(f"    - id={c.id}  {c.name}  ({c.extra})", file=sys.stderr)


def query_item(
    name: str,
    clients: dict,
    *,
    platforms: list[str],
) -> ItemReport:
    report = ItemReport(name=name)
    for key in platforms:
        client = clients.get(key)
        if not client:
            continue
        try:
            item_id, display, candidates = client.search(name)
            warn_candidates(candidates, client.name)
            pr = client.fetch_history(item_id, display or name)
            report.platforms.append(pr)
        except Exception as exc:
            from src.models import HistoryStatus, PlatformReport

            report.platforms.append(
                PlatformReport(
                    platform=key,
                    status=HistoryStatus.ERROR,
                    message=str(exc),
                )
            )
    return report


def cmd_query(args: argparse.Namespace) -> int:
    config = load_config()
    http = HttpClient(config)
    clients: dict = {}
    if "buff" in args.platforms:
        clients["buff"] = BuffClient(config, http)
    if "youpin" in args.platforms:
        clients["youpin"] = YouPinClient(config, http)

    names = load_item_names(
        Path(args.items) if args.items else None,
        args.name,
    )
    if not names:
        print("请通过 --name 或 --items 指定饰品。", file=sys.stderr)
        return 1

    reports: list[ItemReport] = []
    for name in names:
        reports.append(query_item(name, clients, platforms=args.platforms))

    for r in reports:
        print_item_report(r, show_chart=args.chart)

    if args.out:
        out_dir = Path(args.out)
        export_json(reports, out_dir)
        export_csv(reports, out_dir)
        print(f"\n已导出至 {out_dir.resolve()}")
    return 0


def cmd_collect(args: argparse.Namespace) -> int:
    config = load_config()
    http = HttpClient(config)
    store = PriceStore(resolve_path(config.sqlite_path))

    names = load_item_names(
        Path(args.items) if args.items else None,
        args.name,
    )
    if not names:
        print("请通过 --name 或 --items 指定饰品。", file=sys.stderr)
        return 1

    platforms = args.platforms or ["buff", "youpin"]

    if "buff" in platforms:
        buff = BuffClient(config, http)
        for name in names:
            try:
                gid, display, _ = buff.search(name)
                price = buff.fetch_current_price(gid)
                if price is not None:
                    from datetime import date

                    store.upsert_daily(
                        platform="buff",
                        item_id=gid,
                        name=display,
                        day=date.today(),
                        low_price=price,
                    )
                    print(f"[buff] 已采集 {display} ¥{price:.2f}")
            except Exception as exc:
                print(f"[buff] {name} 失败: {exc}", file=sys.stderr)

    if "youpin" in platforms:
        uu = YouPinClient(config, http)
        for name in names:
            try:
                uu.collect_snapshot(name)
                print(f"[youpin] 已采集 {name}")
            except Exception as exc:
                print(f"[youpin] {name} 失败: {exc}", file=sys.stderr)

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="CS 饰品 7 日低价追踪（Buff / 悠悠有品）",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    q = sub.add_parser("query", help="查询 7 日低价走势")
    q.add_argument("--name", "-n", action="append", help="饰品中文名，可重复")
    q.add_argument(
        "--items",
        "-i",
        default=str(ROOT / "items.txt"),
        help="饰品列表文件路径",
    )
    q.add_argument(
        "--platforms",
        "-p",
        default="buff,youpin",
        help="平台列表，逗号分隔: buff,youpin",
    )
    q.add_argument("--out", "-o", help="导出目录 (JSON + CSV)")
    q.add_argument("--chart", action="store_true", help="显示 ASCII 折线")
    q.set_defaults(func=cmd_query)

    c = sub.add_parser("collect", help="采集当日底价到本地 SQLite")
    c.add_argument("--name", "-n", action="append")
    c.add_argument("--items", "-i", default=str(ROOT / "items.txt"))
    c.add_argument("--platforms", "-p", default="buff,youpin")
    c.set_defaults(func=cmd_collect)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    if hasattr(args, "platforms") and isinstance(args.platforms, str):
        args.platforms = [p.strip() for p in args.platforms.split(",") if p.strip()]
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
