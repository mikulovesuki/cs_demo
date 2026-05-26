from __future__ import annotations

import csv
import json
from dataclasses import asdict
from datetime import date
from pathlib import Path

from src.models import ItemReport


def _serialize_report(report: ItemReport) -> dict:
    def platform_dict(pr):
        return {
            "platform": pr.platform,
            "item_id": pr.item_id,
            "current_price": pr.current_price,
            "status": pr.status.value,
            "message": pr.message,
            "daily_lows": [
                {"day": d.day.isoformat(), "price": d.price} for d in pr.daily_lows
            ],
            "metrics": asdict(pr.metrics),
        }

    return {
        "name": report.name,
        "platforms": [platform_dict(p) for p in report.platforms],
    }


def export_json(reports: list[ItemReport], out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "report.json"
    payload = [_serialize_report(r) for r in reports]
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def export_csv(reports: list[ItemReport], out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "report.csv"
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "name",
                "platform",
                "item_id",
                "day",
                "low_price",
                "status",
                "min_7d",
                "max_7d",
                "spread",
                "spread_pct",
                "change_7d",
                "change_7d_pct",
            ]
        )
        for report in reports:
            for pr in report.platforms:
                if pr.daily_lows:
                    for d in pr.daily_lows:
                        writer.writerow(
                            [
                                report.name,
                                pr.platform,
                                pr.item_id,
                                d.day.isoformat(),
                                d.price,
                                pr.status.value,
                                pr.metrics.min_7d,
                                pr.metrics.max_7d,
                                pr.metrics.spread,
                                pr.metrics.spread_pct,
                                pr.metrics.change_7d,
                                pr.metrics.change_7d_pct,
                            ]
                        )
                else:
                    writer.writerow(
                        [
                            report.name,
                            pr.platform,
                            pr.item_id,
                            "",
                            pr.current_price or "",
                            pr.status.value,
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                        ]
                    )
    return path
