from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime

from src.models import DailyLow, FluctuationMetrics, HistoryStatus, PlatformReport


def aggregate_daily_lows(
    points: list[tuple[datetime, float]],
    *,
    days: int,
) -> list[DailyLow]:
    """Group price points by calendar day and take minimum per day."""
    by_day: dict[date, float] = defaultdict(lambda: float("inf"))
    for ts, price in points:
        d = ts.date()
        if price < by_day[d]:
            by_day[d] = price

    valid = {d: p for d, p in by_day.items() if p != float("inf")}
    if not valid:
        return []

    sorted_days = sorted(valid.keys())
    # Keep last N days with data
    cutoff_days = sorted_days[-days:] if len(sorted_days) > days else sorted_days
    return [DailyLow(day=d, price=valid[d]) for d in cutoff_days]


def compute_metrics(daily_lows: list[DailyLow]) -> FluctuationMetrics:
    metrics = FluctuationMetrics(history_days=len(daily_lows))
    if not daily_lows:
        return metrics

    prices = [d.price for d in daily_lows]
    metrics.min_7d = min(prices)
    metrics.max_7d = max(prices)
    metrics.spread = metrics.max_7d - metrics.min_7d
    if metrics.min_7d and metrics.min_7d > 0:
        metrics.spread_pct = (metrics.spread / metrics.min_7d) * 100

    first, last = daily_lows[0].price, daily_lows[-1].price
    metrics.change_7d = last - first
    if first > 0:
        metrics.change_7d_pct = (metrics.change_7d / first) * 100
    return metrics


def build_platform_report(
    platform: str,
    item_id: str | None,
    daily_lows: list[DailyLow],
    *,
    target_days: int,
    current_price: float | None = None,
    message: str = "",
) -> PlatformReport:
    metrics = compute_metrics(daily_lows)
    n = len(daily_lows)
    if n >= target_days:
        status = HistoryStatus.COMPLETE
    elif n >= 2:
        status = HistoryStatus.PARTIAL
    elif n == 1 or current_price is not None:
        status = HistoryStatus.CURRENT_ONLY
    else:
        status = HistoryStatus.ERROR

    return PlatformReport(
        platform=platform,
        item_id=item_id,
        current_price=current_price,
        daily_lows=daily_lows,
        metrics=metrics,
        status=status,
        message=message,
    )
