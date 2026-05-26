from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent


@dataclass
class AppConfig:
    game: str = "csgo"
    days: int = 7
    request_delay_sec: float = 1.5
    max_retries: int = 3
    sqlite_path: str = "data/prices.sqlite"
    buff_cookie: str = ""
    youpin_token: str = ""


def load_config(config_path: Path | None = None) -> AppConfig:
    load_dotenv(ROOT / ".env")
    path = config_path or ROOT / "config.yaml"
    data: dict = {}
    if path.exists():
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
    return AppConfig(
        game=str(data.get("game", "csgo")),
        days=int(data.get("days", 7)),
        request_delay_sec=float(data.get("request_delay_sec", 1.5)),
        max_retries=int(data.get("max_retries", 3)),
        sqlite_path=str(data.get("sqlite_path", "data/prices.sqlite")),
        buff_cookie=os.getenv("BUFF_COOKIE", "").strip(),
        youpin_token=os.getenv("YOUPIN_TOKEN", "").strip(),
    )


def resolve_path(relative: str) -> Path:
    p = Path(relative)
    return p if p.is_absolute() else ROOT / p
