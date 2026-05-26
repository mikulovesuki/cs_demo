from __future__ import annotations

"""
悠悠有品模板级价格走势（非官方接口，可能随版本变更）。

在商品列表页 Network 中常见的走势接口形态；若请求失败则返回空列表，
由 youpin.py 回退到 SQLite 本地采集数据。
"""

from datetime import datetime
from typing import Any

from src.utils.http import HttpClient

YOUPIN_API = "https://api.youpin898.com"


def _youpin_headers(token: str = "") -> dict[str, str]:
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
    if token:
        headers["Authorization"] = (
            token if token.lower().startswith("bearer ") else f"Bearer {token}"
        )
    return headers


def _parse_points(payload: Any) -> list[tuple[datetime, float]]:
    points: list[tuple[datetime, float]] = []

    def walk(node: Any) -> None:
        if isinstance(node, list):
            if len(node) >= 2 and isinstance(node[0], (int, float, str)):
                p = _pair(node[0], node[1])
                if p:
                    points.append(p)
                return
            for child in node:
                walk(child)
        elif isinstance(node, dict):
            if "price" in node or "Price" in node:
                ts = (
                    node.get("time")
                    or node.get("Time")
                    or node.get("date")
                    or node.get("Date")
                    or node.get("timestamp")
                )
                price = node.get("price") or node.get("Price") or node.get("value")
                p = _pair(ts, price)
                if p:
                    points.append(p)
            for key in ("data", "Data", "list", "List", "points", "trendList", "priceList"):
                if key in node:
                    walk(node[key])

    walk(payload)
    return points


def _pair(ts_val: object, price_val: object) -> tuple[datetime, float] | None:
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
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(ts_val.strip()[:19], fmt), price
            except ValueError:
                continue
    return None


def fetch_template_price_trend(
    http: HttpClient,
    template_id: str,
    *,
    days: int = 7,
    token: str = "",
) -> list[tuple[datetime, float]]:
    """
    尝试多个已知/推测的走势接口；全部失败则返回 []。
    """
    candidates = [
        (
            "POST",
            f"{YOUPIN_API}/api/youpin/commodity/template/price/trend",
            {"templateId": int(template_id), "day": days, "gameId": 730},
        ),
        (
            "POST",
            f"{YOUPIN_API}/api/homepage/v2/detail/template/price/trend",
            {"templateId": str(template_id), "day": days, "gameId": "730"},
        ),
        (
            "POST",
            f"{YOUPIN_API}/api/youpin/bff/commodity/template/price/trend",
            {"templateId": int(template_id), "days": days},
        ),
    ]

    headers = _youpin_headers(token)
    for method, url, body in candidates:
        try:
            if method == "POST":
                payload = http.post_json(url, headers=headers, json=body)
            else:
                payload = http.get_json(url, headers=headers, params=body)
            code = payload.get("code") if isinstance(payload, dict) else payload.get("Code")
            if code not in (None, 0, "0", "OK"):
                continue
            pts = _parse_points(payload)
            if pts:
                return pts
        except Exception:
            continue
    return []
