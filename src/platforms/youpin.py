from __future__ import annotations

from datetime import date

from src.analysis.fluctuation import aggregate_daily_lows, build_platform_report
from src.config import resolve_path
from src.models import HistoryStatus, PlatformReport, SearchCandidate
from src.platforms import youpin_history
from src.platforms.base import PlatformClient
from src.storage.sqlite import PriceStore

YOUPIN_API = "https://api.youpin898.com"


class YouPinClient(PlatformClient):
    name = "youpin"

    def __init__(self, config, http) -> None:
        super().__init__(config, http)
        self.store = PriceStore(resolve_path(config.sqlite_path))

    def _headers(self) -> dict[str, str]:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "application/json, text/plain, */*",
            "Content-Type": "application/json;charset=UTF-8",
            "AppType": "1",
            "Origin": "https://www.youpin898.com",
            "Referer": "https://www.youpin898.com/",
        }
        token = self.config.youpin_token
        if token:
            headers["Authorization"] = (
                token if token.lower().startswith("bearer ") else f"Bearer {token}"
            )
        return headers

    def search(self, chinese_name: str) -> tuple[str, str, list[SearchCandidate]]:
        payload = self.http.post_json(
            f"{YOUPIN_API}/api/homepage/es/template/GetCsGoPagedList",
            headers=self._headers(),
            json={
                "listType": "30",
                "gameId": "730",
                "keyWords": chinese_name,
                "pageIndex": 1,
                "pageSize": 20,
                "sortType": "0",
                "listSortType": "2",
            },
        )
        code = payload.get("Code", payload.get("code"))
        if code not in (0, "0", None):
            msg = payload.get("Msg") or payload.get("msg") or payload
            hint = ""
            if "登录" in str(msg) and not self.config.youpin_token:
                hint = " 请在 .env 中配置 YOUPIN_TOKEN（浏览器登录后从 API 请求头复制 Bearer Token）。"
            raise ValueError(f"悠悠有品搜索失败: {msg}{hint}")

        items = (payload.get("Data") or {}).get("Items") or []
        if not items:
            raise ValueError(f"悠悠有品未找到饰品: {chinese_name}")

        name_norm = chinese_name.strip()

        def item_name(item: dict) -> str:
            return (item.get("CommodityName") or item.get("Name") or "").strip()

        exact = [i for i in items if item_name(i) == name_norm]
        pool = exact if exact else items
        best = pool[0]
        template_id = str(best.get("Id") or best.get("TemplateId"))
        display = item_name(best)

        candidates: list[SearchCandidate] = []
        if len(pool) > 1 and not exact:
            for item in pool[:5]:
                candidates.append(
                    SearchCandidate(
                        id=str(item.get("Id")),
                        name=item_name(item),
                        extra=f"在售 {item.get('OnSaleCount', '')}",
                    )
                )
        return template_id, display, candidates

    def fetch_current_price(self, item_id: str) -> float | None:
        payload = self.http.post_json(
            f"{YOUPIN_API}/api/homepage/v2/detail/commodity/list/sell",
            headers=self._headers(),
            json={"templateId": str(item_id)},
        )
        code = payload.get("Code")
        if code == 84104:
            raise ValueError("悠悠有品风控，暂时无法获取价格，请稍后重试。")
        if code not in (0, "0", None):
            return None
        lst = (payload.get("Data") or {}).get("CommodityList") or []
        if not lst:
            return None
        return float(lst[0].get("Price"))

    def _load_sqlite_daily(self, template_id: str, chinese_name: str) -> list[tuple[date, float]]:
        rows = self.store.get_daily_lows(
            platform=self.name,
            item_id=template_id,
            name=chinese_name,
            days=self.config.days,
        )
        return rows

    def fetch_history(self, item_id: str, chinese_name: str) -> PlatformReport:
        messages: list[str] = []
        try:
            current = self.fetch_current_price(item_id)
        except Exception as exc:
            current = None
            messages.append(str(exc))

        points = youpin_history.fetch_template_price_trend(
            self.http,
            item_id,
            days=self.config.days,
            token=self.config.youpin_token,
        )
        daily = aggregate_daily_lows(points, days=self.config.days) if points else []

        if len(daily) < self.config.days:
            sqlite_rows = self._load_sqlite_daily(item_id, chinese_name)
            if sqlite_rows:
                from src.models import DailyLow

                sqlite_daily = [DailyLow(day=d, price=p) for d, p in sqlite_rows]
                # Merge: prefer API days, fill gaps from sqlite
                merged: dict[date, float] = {d.day: d.price for d in daily}
                for d, p in sqlite_rows:
                    if d not in merged:
                        merged[d] = p
                sorted_days = sorted(merged.keys())[-self.config.days :]
                daily = [DailyLow(day=d, price=merged[d]) for d in sorted_days]
                messages.append(f"已合并本地采集 {len(sqlite_rows)} 天数据。")

        if not daily and current is not None:
            messages.append(
                "未获取到 7 日走势 API 数据。请运行 `python -m src.main collect` 每日采集，"
                "或等待本地库满 7 天。"
            )

        msg = " ".join(messages)
        report = build_platform_report(
            self.name,
            item_id,
            daily,
            target_days=self.config.days,
            current_price=current,
            message=msg,
        )
        if not daily and current is not None:
            report.status = HistoryStatus.CURRENT_ONLY
        return report

    def collect_snapshot(self, chinese_name: str) -> PlatformReport:
        """Record today's lowest price into SQLite."""
        item_id, display, _ = self.search(chinese_name)
        price = self.fetch_current_price(item_id)
        if price is None:
            raise ValueError(f"无法获取悠悠有品现价: {chinese_name}")
        self.store.upsert_daily(
            platform=self.name,
            item_id=item_id,
            name=display,
            day=date.today(),
            low_price=price,
        )
        return self.fetch_history(item_id, display)
