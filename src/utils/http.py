from __future__ import annotations

import time
from typing import Any

import requests

from src.config import AppConfig


class HttpClient:
    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.session = requests.Session()

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
        timeout: int = 15,
    ) -> requests.Response:
        last_error: Exception | None = None
        for attempt in range(self.config.max_retries):
            try:
                resp = self.session.request(
                    method,
                    url,
                    headers=headers,
                    params=params,
                    json=json,
                    timeout=timeout,
                )
                resp.raise_for_status()
                time.sleep(self.config.request_delay_sec)
                return resp
            except requests.RequestException as exc:
                last_error = exc
                if attempt < self.config.max_retries - 1:
                    time.sleep(2**attempt)
        assert last_error is not None
        raise last_error

    def get_json(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
    ) -> Any:
        return self.request("GET", url, headers=headers, params=params).json()

    def post_json(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        json: dict[str, Any] | None = None,
    ) -> Any:
        return self.request("POST", url, headers=headers, json=json).json()
