"""Натальна карта: Kerykeion, тропічний зодіак, Плацідус, середня Ліліт."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from kerykeion import AstrologicalSubjectFactory

SIGNS = ("Ari", "Tau", "Gem", "Can", "Leo", "Vir", "Lib", "Sco", "Sag", "Cap", "Aqu", "Pis")
PLANETS = (
    "sun",
    "moon",
    "mercury",
    "venus",
    "mars",
    "jupiter",
    "saturn",
    "uranus",
    "neptune",
    "pluto",
)
HOUSES = (
    "first",
    "second",
    "third",
    "fourth",
    "fifth",
    "sixth",
    "seventh",
    "eighth",
    "ninth",
    "tenth",
    "eleventh",
    "twelfth",
)
_POINTS = [p.capitalize() for p in PLANETS] + ["Mean_Lilith", "Ascendant", "Medium_Coeli"]


class NonexistentTime(ValueError):
    """Такого місцевого часу не було: стрілки перевели вперед."""


def sign_of(longitude: float) -> str:
    return SIGNS[int(longitude // 30) % 12]


@dataclass
class Chart:
    """Довготи в градусах. Без часу народження немає кутів і домів."""

    positions: dict[str, float]
    houses: dict[str, int] = field(default_factory=dict)
    cusp_signs: dict[int, str] = field(default_factory=dict)
    has_time: bool = True

    def sign(self, point: str) -> str:
        return sign_of(self.positions[point])

    def in_house(self, *numbers: int) -> list[str]:
        return [p for p in PLANETS if self.houses.get(p) in numbers]


def to_utc(day: date, at: time, tz: str) -> tuple[datetime, bool]:
    """Місцевий час у UTC за історичними правилами поясу.

    Другий елемент каже, що година повторювалася через переведення стрілок:
    тоді береться перша з двох.
    """
    zone = ZoneInfo(tz)
    local = datetime.combine(day, at, tzinfo=zone)
    utc = local.astimezone(UTC)
    if utc.astimezone(zone).replace(tzinfo=None) != local.replace(tzinfo=None):
        raise NonexistentTime
    return utc, local.utcoffset() != local.replace(fold=1).utcoffset()


def _subject(utc: datetime, lat: float, lng: float):
    return AstrologicalSubjectFactory.from_birth_data(
        "chart",
        utc.year,
        utc.month,
        utc.day,
        utc.hour,
        utc.minute,
        lat=lat,
        lng=lng,
        tz_str="UTC",
        city="-",
        nation="-",
        online=False,
        active_points=_POINTS,
    )


def chart_at(utc: datetime, lat: float, lng: float) -> Chart:
    s = _subject(utc, lat, lng)
    positions = {p: getattr(s, p).abs_pos for p in PLANETS}
    positions |= {
        "lilith": s.mean_lilith.abs_pos,
        "asc": s.ascendant.abs_pos,
        "mc": s.medium_coeli.abs_pos,
    }
    houses = {
        p: HOUSES.index(getattr(s, n).house.split("_")[0].lower()) + 1
        for p, n in [(p, p) for p in PLANETS] + [("lilith", "mean_lilith")]
    }
    cusps = {i + 1: getattr(s, f"{h}_house").sign for i, h in enumerate(HOUSES)}
    return Chart(positions, houses, cusps)


def without_time(chart: Chart, *, drop_moon: bool) -> Chart:
    hidden = {"asc", "mc"} | ({"moon"} if drop_moon else set())
    return Chart(
        {k: v for k, v in chart.positions.items() if k not in hidden},
        has_time=False,
    )


def birth_chart(day: date, at: time | None, tz: str, lat: float, lng: float) -> Chart:
    if at is not None:
        return chart_at(to_utc(day, at, tz)[0], lat, lng)
    zone = ZoneInfo(tz)
    noon = datetime.combine(day, time(12), tzinfo=zone).astimezone(UTC)
    start = datetime.combine(day, time(0), tzinfo=zone).astimezone(UTC)
    end = datetime.combine(day + timedelta(days=1), time(0), tzinfo=zone).astimezone(UTC)
    moon_moves = chart_at(start, lat, lng).sign("moon") != chart_at(end, lat, lng).sign("moon")
    return without_time(chart_at(noon, lat, lng), drop_moon=moon_moves)
