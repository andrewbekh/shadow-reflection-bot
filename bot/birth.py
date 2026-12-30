"""Розбір вільного повідомлення з датою, часом і містом народження."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, time

MONTHS = (
    ("січня", "січень", "января", "январь"),
    ("лютого", "лютий", "февраля", "февраль"),
    ("березня", "березень", "марта", "март"),
    ("квітня", "квітень", "апреля", "апрель"),
    ("травня", "травень", "мая", "май"),
    ("червня", "червень", "июня", "июнь"),
    ("липня", "липень", "июля", "июль"),
    ("серпня", "серпень", "августа", "август"),
    ("вересня", "вересень", "сентября", "сентябрь"),
    ("жовтня", "жовтень", "октября", "октябрь"),
    ("листопада", "листопад", "ноября", "ноябрь"),
    ("грудня", "грудень", "декабря", "декабрь"),
)
_MONTH_NUMBER = {word: i + 1 for i, words in enumerate(MONTHS) for word in words}

_ISO = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
_NUMERIC = re.compile(r"\b(\d{1,2})\s?[./-]\s?(\d{1,2})\s?[./-]\s?(\d{4}|\d{2})\b(?![:.]\d)")
_WORDS = re.compile(rf"\b(\d{{1,2}})\s+({'|'.join(_MONTH_NUMBER)})\s+(\d{{4}})\b", re.I)
_TIME = re.compile(
    r"(?<![\d:.])(\d{1,2})[:.](\d{2})(?::\d{2})?(?![\d:.]\d|\d)\s*([ap]\.?m\b\.?)?", re.I
)
_HOUR = re.compile(r"(?<!\d)(\d{1,2})\s*(?:год(?:ина|ині|ини|ин)?|часов|часа|час)\b\.?", re.I)
_NO_TIME = re.compile(
    r"(?:час(?:у)?\s+)?(?:точно\s+)?(?:не\s+(?:знаю|пам['’ʼ]?ятаю|помню)|невідом\w*|неизвест\w*)"
    r"(?:\s+(?:точн\w+\s+)?(?:час\w*|время|годин\w*))?",
    re.I,
)
_FILLER = re.compile(
    r"^(?:о|об|в|у|м|місто|мiсто|город|г|с|село|смт|час|дата|року|рік|года|год|р|народився|"
    r"народилася|народилась|родился|родилась|я|це)(?:[.:\s]+|$)",
    re.I,
)


class BadInput(ValueError):
    """Код помилки: date, year, time."""


@dataclass(frozen=True)
class Parsed:
    day: date | None = None
    at: time | None = None
    no_time: bool = False
    place: str | None = None


def _take(pattern: re.Pattern, text: str) -> tuple[re.Match | None, str]:
    match = pattern.search(text)
    return match, f"{text[: match.start()]} , {text[match.end() :]}" if match else text


def parse(text: str) -> Parsed:
    day = at = None
    text = " ".join(text.split())

    if (found := _take(_ISO, text))[0]:
        year, month, number = map(int, found[0].groups())
    elif (found := _take(_WORDS, text))[0]:
        number, month, year = (
            int(found[0][1]),
            _MONTH_NUMBER[found[0][2].lower()],
            int(found[0][3]),
        )
    elif (found := _take(_NUMERIC, text))[0]:
        number, month, year = map(int, found[0].groups())
        if len(found[0][3]) == 2:
            raise BadInput("year")
    if found[0]:
        try:
            day = date(year, month, number)
        except ValueError:
            raise BadInput("date") from None
        text = found[1]

    match, text = _take(_TIME, text)
    if not match:
        match, text = _take(_HOUR, text)
    if match:
        hour, minute = int(match[1]), int(match[2]) if match.re is _TIME else 0
        half = (match[3] or "").lower()[:1] if match.re is _TIME else ""
        if half:
            if not 1 <= hour <= 12:
                raise BadInput("time")
            hour = hour % 12 + 12 * (half == "p")
        try:
            at = time(hour, minute)
        except ValueError:
            raise BadInput("time") from None

    match, text = _take(_NO_TIME, text)
    no_time = bool(match) and at is None

    parts = []
    for part in text.split(","):
        part = part.strip(' .;:"«»()')
        while (shorter := _FILLER.sub("", part).strip()) != part:
            part = shorter
        if part:
            parts.append(part)
    place = ", ".join(parts) or None
    if place and re.search(r"\d", place):
        raise BadInput("date" if day is None else "time")
    return Parsed(day, at, no_time, place)


def format_day(day: date) -> str:
    return f"{day.day} {MONTHS[day.month - 1][0]} {day.year}"
