from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class HistoryStatus(str, Enum):
    COMPLETE = "complete"
    PARTIAL = "partial"
    CURRENT_ONLY = "current_only"
    ERROR = "error"


@dataclass
class DailyLow:
    day: date
    price: float


@dataclass
class FluctuationMetrics:
    min_7d: float | None = None
    max_7d: float | None = None
    spread: float | None = None
    spread_pct: float | None = None
    change_7d: float | None = None
    change_7d_pct: float | None = None
    history_days: int = 0


@dataclass
class PlatformReport:
    platform: str
    item_id: str | None = None
    current_price: float | None = None
    daily_lows: list[DailyLow] = field(default_factory=list)
    metrics: FluctuationMetrics = field(default_factory=FluctuationMetrics)
    status: HistoryStatus = HistoryStatus.ERROR
    message: str = ""


@dataclass
class ItemReport:
    name: str
    platforms: list[PlatformReport] = field(default_factory=list)


@dataclass
class SearchCandidate:
    id: str
    name: str
    extra: str = ""
