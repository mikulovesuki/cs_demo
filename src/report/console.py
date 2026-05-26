from __future__ import annotations

from src.models import FluctuationMetrics, ItemReport, PlatformReport


def _fmt_price(v: float | None) -> str:
    if v is None:
        return "-"
    return f"{v:.2f}"


def _fmt_pct(v: float | None) -> str:
    if v is None:
        return "-"
    return f"{v:+.2f}%"


def format_metrics(m: FluctuationMetrics) -> str:
    return (
        f"7日最低: {_fmt_price(m.min_7d)}  "
        f"7日最高: {_fmt_price(m.max_7d)}  "
        f"浮动: {_fmt_price(m.spread)} ({_fmt_pct(m.spread_pct)})  "
        f"7日变化: {_fmt_price(m.change_7d)} ({_fmt_pct(m.change_7d_pct)})"
    )


def ascii_chart(daily_lows: list, width: int = 40) -> str:
    if len(daily_lows) < 2:
        return ""
    prices = [d.price for d in daily_lows]
    lo, hi = min(prices), max(prices)
    span = hi - lo or 1.0
    lines: list[str] = []
    for d in daily_lows:
        bar_len = int(((d.price - lo) / span) * (width - 1)) + 1
        bar = "#" * bar_len
        lines.append(f"  {d.day.strftime('%m-%d')}  {d.price:>8.2f}  {bar}")
    return "\n".join(lines)


def print_platform_report(pr: PlatformReport, *, show_chart: bool = False) -> None:
    label = pr.platform.upper()
    id_part = f"  {pr.platform}_id={pr.item_id}" if pr.item_id else ""
    print(f"\n[{label}]{id_part}  status={pr.status.value}")
    if pr.message:
        print(f"  备注: {pr.message}")
    if pr.current_price is not None:
        print(f"  当前底价: ¥{pr.current_price:.2f}")

    if pr.daily_lows:
        print("  日期        低价(¥)")
        for d in pr.daily_lows:
            print(f"  {d.day.strftime('%Y-%m-%d')}   {d.price:>8.2f}")
        print(f"  {format_metrics(pr.metrics)}")
        if show_chart:
            chart = ascii_chart(pr.daily_lows)
            if chart:
                print(chart)
    elif pr.status.value == "partial":
        print(f"  已采集 {pr.metrics.history_days}/{7} 天")


def print_item_report(report: ItemReport, *, show_chart: bool = False) -> None:
    print("\n" + "=" * 50)
    print(f"饰品: {report.name}")
    print("=" * 50)
    for pr in report.platforms:
        print_platform_report(pr, show_chart=show_chart)
