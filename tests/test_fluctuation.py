from __future__ import annotations

import unittest
from datetime import date, datetime

from src.analysis.fluctuation import (
    aggregate_daily_lows,
    build_platform_report,
    compute_metrics,
)
from src.models import HistoryStatus


class TestFluctuation(unittest.TestCase):
    def test_aggregate_daily_lows_takes_min_per_day(self):
        points = [
            (datetime(2025, 5, 20, 10, 0), 130.0),
            (datetime(2025, 5, 20, 18, 0), 125.0),
            (datetime(2025, 5, 21, 12, 0), 128.0),
        ]
        daily = aggregate_daily_lows(points, days=7)
        self.assertEqual(len(daily), 2)
        self.assertEqual(daily[0].day, date(2025, 5, 20))
        self.assertEqual(daily[0].price, 125.0)
        self.assertEqual(daily[1].price, 128.0)

    def test_compute_metrics(self):
        from src.models import DailyLow

        daily = [
            DailyLow(date(2025, 5, 20), 100.0),
            DailyLow(date(2025, 5, 21), 110.0),
            DailyLow(date(2025, 5, 22), 105.0),
        ]
        m = compute_metrics(daily)
        self.assertEqual(m.min_7d, 100.0)
        self.assertEqual(m.max_7d, 110.0)
        self.assertEqual(m.spread, 10.0)
        self.assertAlmostEqual(m.spread_pct, 10.0)
        self.assertEqual(m.change_7d, 5.0)
        self.assertAlmostEqual(m.change_7d_pct, 5.0)

    def test_build_platform_report_complete(self):
        from src.models import DailyLow

        daily = [DailyLow(date(2025, 5, d), 100.0 + d) for d in range(20, 27)]
        report = build_platform_report("buff", "1", daily, target_days=7)
        self.assertEqual(report.status, HistoryStatus.COMPLETE)
        self.assertEqual(report.metrics.history_days, 7)

    def test_build_platform_report_partial(self):
        from src.models import DailyLow

        daily = [
            DailyLow(date(2025, 5, 20), 100.0),
            DailyLow(date(2025, 5, 21), 101.0),
            DailyLow(date(2025, 5, 22), 102.0),
        ]
        report = build_platform_report("youpin", "99", daily, target_days=7)
        self.assertEqual(report.status, HistoryStatus.PARTIAL)


if __name__ == "__main__":
    unittest.main()
