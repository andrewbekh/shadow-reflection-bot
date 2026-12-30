"""Налаштування зі змінних середовища або файлу .env."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    telegram_token: str
    anthropic_key: str | None
    model: str
    ai_monthly_limit: int
    data_dir: Path
    data_key: str | None


def load_config() -> Config:
    load_dotenv()
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("Немає TELEGRAM_BOT_TOKEN. Впиши його у файл .env, див. README.md.")
    return Config(
        telegram_token=token,
        anthropic_key=os.getenv("ANTHROPIC_API_KEY", "").strip() or None,
        model=os.getenv("ANTHROPIC_MODEL", "").strip() or "claude-sonnet-5-6",
        ai_monthly_limit=int(os.getenv("AI_MONTHLY_LIMIT", "").strip() or 500),
        data_dir=Path(os.getenv("DATA_DIR", "").strip() or "data"),
        data_key=os.getenv("DATA_KEY", "").strip() or None,
    )
