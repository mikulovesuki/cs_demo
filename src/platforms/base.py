from __future__ import annotations

from abc import ABC, abstractmethod

from src.config import AppConfig
from src.models import DailyLow, PlatformReport, SearchCandidate
from src.utils.http import HttpClient


class PlatformClient(ABC):
    name: str

    def __init__(self, config: AppConfig, http: HttpClient) -> None:
        self.config = config
        self.http = http

    @abstractmethod
    def search(self, chinese_name: str) -> tuple[str, str, list[SearchCandidate]]:
        """Return (resolved_id, display_name, ambiguous_candidates)."""

    @abstractmethod
    def fetch_history(self, item_id: str, chinese_name: str) -> PlatformReport:
        """Fetch 7-day low price history."""

    @abstractmethod
    def fetch_current_price(self, item_id: str) -> float | None:
        """Fetch current lowest listing price."""
