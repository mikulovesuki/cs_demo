from __future__ import annotations

from datetime import datetime

from src.analysis.fluctuation import aggregate_daily_lows, build_platform_report
from src.models import HistoryStatus, PlatformReport, SearchCandidate
from src.platforms.base import PlatformClient

BUFF_BASE = "https://buff.163.com"


class BuffClient(PlatformClient):
    name = "buff"

    def _headers(self) -> dict[str, str]:
        if not self.config.buff_cookie:
            raise ValueError(
                "未配置 BUFF_COOKIE。请复制 .env.example 为 .env 并填入登录后的 Cookie。"
            )
        return {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Cookie": self.config.buff_cookie,
            "Host": "buff.163.com",
            "Referer": "https://buff.163.com/market/?game=csgo",
            "X-Requested-With": "XMLHttpRequest",
        }

    def _check_api(self, payload: dict) -> None:
        if payload.get("code") == "Login Required" or "login" in str(payload).lower():
            raise ValueError("Buff Cookie 已失效，请重新登录 buff.163.com 并更新 .env 中的 BUFF_COOKIE。")
        if payload.get("code") not in (None, "OK", 0, "0"):
            msg = payload.get("error") or payload.get("msg") or str(payload)
            raise ValueError(f"Buff API 错误: {msg}")

    def search(self, chinese_name: str) -> tuple[str, str, list[SearchCandidate]]:
        data = self.http.get_json(
            f"{BUFF_BASE}/api/market/goods",
            headers=self._headers(),
            params={
                "game": self.config.game,
                "search": chinese_name,
                "page_num": 1,
                "page_size": 20,
            },
        )
        self._check_api(data)
        items = data.get("data", {}).get("items") or []
        if not items:
            raise ValueError(f"Buff 未找到饰品: {chinese_name}")

        name_norm = chinese_name.strip()

        def item_name(item: dict) -> str:
            info = item.get("goods_info") or {}
            return (info.get("name") or item.get("name") or "").strip()

        exact = [i for i in items if item_name(i) == name_norm]
        pool = exact if exact else items

        def sell_num(item: dict) -> int:
            try:
                return int(item.get("sell_num") or 0)
            except (TypeError, ValueError):
                return 0

        pool.sort(key=sell_num, reverse=True)
        best = pool[0]
        goods_id = str(best["id"])
        display = item_name(best)

        candidates: list[SearchCandidate] = []
        if len(pool) > 1 and not exact:
            for item in pool[:5]:
                candidates.append(
                    SearchCandidate(
                        id=str(item["id"]),
                        name=item_name(item),
                        extra=f"在售 {sell_num(item)}",
                    )
                )

        return goods_id, display, candidates

    def fetch_current_price(self, item_id: str) -> float | None:
        data = self.http.get_json(
            f"{BUFF_BASE}/api/market/goods/info",
            headers=self._headers(),
            params={"game": self.config.game, "goods_id": item_id},
        )
        self._check_api(data)
        info = data.get("data") or {}
        raw = info.get("sell_min_price")
        if raw is None:
            return None
        return float(raw)

    def _parse_price_history(self, payload: dict) -> list[tuple[datetime, float]]:
        """Parse Buff price_history response into (datetime, price) pairs."""
        data = payload.get("data") or {}
        raw = (
            data.get("price_history")
            or data.get("lines")
            or payload.get("price_history")
            or []
        )

        points: list[tuple[datetime, float]] = []

        if isinstance(raw, list):
            for entry in raw:
                if isinstance(entry, (list, tuple)) and len(entry) >= 2:
                    ts_val, price_val = entry[0], entry[1]
                elif isinstance(entry, dict):
                    ts_val = entry.get("datetime") or entry.get("timestamp") or entry.get("time")
                    price_val = entry.get("price") or entry.get("value") or entry.get("sell_min_price")
                else:
                    continue
                points.append(self._to_point(ts_val, price_val))

        # Some responses nest under lines: [{price_history: [...]}]
        if not points and isinstance(data.get("lines"), list):
            for line in data["lines"]:
                if isinstance(line, dict):
                    nested = line.get("price_history") or line.get("points") or []
                    for entry in nested:
                        if isinstance(entry, (list, tuple)) and len(entry) >= 2:
                            points.append(self._to_point(entry[0], entry[1]))

        return [p for p in points if p is not None]

    def _to_point(self, ts_val: object, price_val: object) -> tuple[datetime, float] | None:
        try:
            price = float(price_val)
        except (TypeError, ValueError):
            return None

        if isinstance(ts_val, (int, float)):
            ts = float(ts_val)
            if ts > 1e12:
                ts /= 1000
            return datetime.fromtimestamp(ts), price

        if isinstance(ts_val, str):
            s = ts_val.strip()[:19]
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
                try:
                    return datetime.strptime(s, fmt), price
                except ValueError:
                    continue
        return None

    def fetch_history(self, item_id: str, chinese_name: str) -> PlatformReport:
        try:
            payload = self.http.get_json(
                f"{BUFF_BASE}/api/market/goods/price_history/buff",
                headers=self._headers(),
                params={
                    "game": self.config.game,
                    "goods_id": item_id,
                    "days": self.config.days,
                    "currency": "CNY",
                    "buff_price_type": 2,
                },
            )
            self._check_api(payload)
            points = self._parse_price_history(payload)
            daily = aggregate_daily_lows(points, days=self.config.days)
            current = self.fetch_current_price(item_id)
            msg = ""
            if not daily:
                msg = "未解析到历史价格点，请检查 Cookie 或接口变更。"
            return build_platform_report(
                self.name,
                item_id,
                daily,
                target_days=self.config.days,
                current_price=current,
                message=msg,
            )
        except Exception as exc:
            return PlatformReport(
                platform=self.name,
                item_id=item_id,
                status=HistoryStatus.ERROR,
                message=str(exc),
            )
