from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path


class PriceStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        conn = self._connect()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS price_snapshots (
                    platform TEXT NOT NULL,
                    item_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    day TEXT NOT NULL,
                    low_price REAL NOT NULL,
                    recorded_at TEXT NOT NULL DEFAULT (datetime('now')),
                    PRIMARY KEY (platform, item_id, day)
                )
                """
            )
            conn.commit()
        finally:
            conn.close()

    def upsert_daily(
        self,
        *,
        platform: str,
        item_id: str,
        name: str,
        day: date,
        low_price: float,
    ) -> None:
        conn = self._connect()
        try:
            conn.execute(
                """
                INSERT INTO price_snapshots (platform, item_id, name, day, low_price)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(platform, item_id, day) DO UPDATE SET
                    low_price = min(low_price, excluded.low_price),
                    name = excluded.name,
                    recorded_at = datetime('now')
                """,
                (platform, item_id, name, day.isoformat(), low_price),
            )
            conn.commit()
        finally:
            conn.close()

    def get_daily_lows(
        self,
        *,
        platform: str,
        item_id: str,
        name: str,
        days: int,
    ) -> list[tuple[date, float]]:
        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT day, low_price FROM price_snapshots
                WHERE platform = ? AND item_id = ?
                ORDER BY day DESC
                LIMIT ?
                """,
                (platform, item_id, days),
            ).fetchall()
        finally:
            conn.close()
        result = [(date.fromisoformat(r["day"]), float(r["low_price"])) for r in rows]
        result.reverse()
        return result

    def collect_buff(self, item_id: str, name: str, low_price: float, day: date | None = None) -> None:
        self.upsert_daily(
            platform="buff",
            item_id=item_id,
            name=name,
            day=day or date.today(),
            low_price=low_price,
        )
