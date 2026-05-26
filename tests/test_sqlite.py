from __future__ import annotations

import tempfile
import unittest
from datetime import date
from pathlib import Path

from src.storage.sqlite import PriceStore


class TestSqlite(unittest.TestCase):
    def test_upsert_keeps_daily_min(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = PriceStore(Path(tmp) / "t.db")
            store.upsert_daily(
                platform="youpin",
                item_id="1",
                name="测试",
                day=date(2025, 5, 20),
                low_price=100.0,
            )
            store.upsert_daily(
                platform="youpin",
                item_id="1",
                name="测试",
                day=date(2025, 5, 20),
                low_price=95.0,
            )
            rows = store.get_daily_lows(
                platform="youpin", item_id="1", name="测试", days=7
            )
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0][1], 95.0)


if __name__ == "__main__":
    unittest.main()
