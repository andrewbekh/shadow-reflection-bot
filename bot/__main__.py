"""Запуск: python -m bot"""

from __future__ import annotations

import asyncio
import logging

import anthropic
from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.types import BotCommand

from .ai import Writer
from .archetypes import load_baseline
from .cities import Cities
from .config import load_config
from .handlers import build_dispatcher
from .messages import COMMANDS
from .service import Service
from .storage import Storage, load_key


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    # Kerykeion пише в журнал широту місця народження, коли воно за полярним колом.
    logging.getLogger("kerykeion").setLevel(logging.ERROR)
    config = load_config()
    load_baseline()
    config.data_dir.mkdir(parents=True, exist_ok=True)
    key = load_key(config.data_dir, config.data_key)
    storage = Storage(config.data_dir / "bot.sqlite", key)
    writer = None
    if config.anthropic_key:
        client = anthropic.AsyncAnthropic(api_key=config.anthropic_key, timeout=120, max_retries=1)
        writer = Writer(client, config.model)
        logging.info("Тексти пише %s", config.model)
    else:
        logging.info("ANTHROPIC_API_KEY не задано: працюю з готовими текстами")
    logging.info("Готую базу міст (перший раз до хвилини)")
    cities = Cities(config.data_dir / "cities.sqlite")
    service = Service(storage, writer, config.ai_monthly_limit)
    dispatcher = build_dispatcher(service, cities, ai=writer is not None)
    async with Bot(config.telegram_token, default=DefaultBotProperties(parse_mode="HTML")) as bot:
        await bot.set_my_commands(
            [BotCommand(command=c, description=d) for c, d in COMMANDS.items()]
        )
        await dispatcher.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
