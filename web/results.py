"""Від даних форми до того, що показує сторінка. Розрахунок і тексти бере з пакета bot."""

from __future__ import annotations

import json
from datetime import date, time
from functools import cache
from pathlib import Path

from bot.archetypes import top_archetypes
from bot.birth import format_day
from bot.chart import NonexistentTime, birth_chart, to_utc
from bot.cities import Cities
from bot.profile import (
    POINTS,
    SPHERES,
    first_sphere,
    ready_profile,
    ready_questions,
    sphere_order,
    texts,
)

ADULT = 18
TAROT = Path(__file__).parent.parent / "data" / "tarot"


class FormError(ValueError):
    """Повідомлення для людини та поле форми, якого воно стосується."""

    def __init__(self, field: str, text: str):
        super().__init__(text)
        self.field = field


def find_places(cities: Cities, query: str) -> list[dict]:
    title = " ".join(query.split(",")[0].split())
    return [{"id": c.id, "label": cities.describe(c, title)} for c in cities.search(query)]


def _day(text: str) -> date:
    try:
        day = date.fromisoformat(text)
    except ValueError:
        raise FormError("day", "Вкажи дату народження.") from None
    today = date.today()
    if day.year < 1900 or day > today:
        raise FormError("day", "Перевір рік: карта рахується для дат від 1900 року до сьогодні.")
    if today.year - day.year - ((today.month, today.day) < (day.month, day.day)) < ADULT:
        raise FormError("day", "Ці питання лише для дорослих, від 18 років.")
    return day


def _time(text: str | None) -> time | None:
    if text is None:
        return None
    try:
        return time.fromisoformat(text).replace(second=0, microsecond=0, tzinfo=None)
    except ValueError:
        raise FormError("at", "Вкажи час або познач, що не знаєш його.") from None


@cache
def tarot_cards() -> dict[str, dict]:
    """Карти Таро за ключем архетипу."""
    cards = json.loads((TAROT / "cards.json").read_text("utf-8"))["cards"]
    return {
        key: {
            "name": card["card_uk"],
            "reason": card["reason"],
            "shadow": card["shadow"],
            "alt": card["alt"],
            "image": f"tarot/{card['image']}",
        }
        for key, card in cards.items()
    }


def build_result(cities: Cities, form: dict) -> dict:
    day, at = _day(str(form.get("day") or "")), _time(form.get("at"))
    city = cities.get(form["city"]) if isinstance(form.get("city"), int) else None
    if not city:
        raise FormError("place", "Обери місце народження зі списку.")

    repeated = False
    if at:
        try:
            repeated = to_utc(day, at, city.tz)[1]
        except NonexistentTime:
            raise FormError(
                "at", "Такого часу того дня не було: годинник саме перевели вперед. Перевір час."
            ) from None
    chart = birth_chart(day, at, city.tz, city.lat, city.lng)
    places = top_archetypes(chart)
    cards, turns = tarot_cards(), sum(len(p.archetypes) for p in places)
    first = first_sphere(chart)
    title = " ".join(str(form.get("title") or city.name).split())[:80]
    return {
        "birth": ", ".join(
            [
                format_day(day),
                f"{at:%H:%M}" if at else "час невідомий",
                cities.describe(city, title),
            ]
        ),
        "hasTime": chart.has_time,
        "repeatedHour": repeated,
        "archetypes": [
            {"key": a, "name": texts()[a]["name"], "main": i == 0, "tarot": cards[a]}
            for i, place in enumerate(places)
            for a in place.archetypes
        ],
        "profile": ready_profile(chart, places),
        "start": {"sphere": SPHERES[first[0]], "planet": POINTS[first[1]]} if first else None,
        "spheres": [
            {
                "key": s,
                "name": SPHERES[s],
                "sets": [ready_questions(places, s, turn) for turn in range(turns)],
            }
            for s in sphere_order(chart)
        ],
    }
