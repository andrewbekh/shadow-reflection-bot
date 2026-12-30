"""Показники чотирьох фігур, факти для мовної моделі й готовий профіль без неї."""

from __future__ import annotations

import json
from functools import cache

from .archetypes import DATA, Place, Reason
from .chart import Chart

SPHERES = {
    "purpose": "Призначення й реалізація",
    "love": "Стосунки та любов",
    "money": "Гроші й безпека",
    "work": "Самовираження в роботі",
}
SPHERE_HOUSES = {1: "purpose", 9: "purpose", 5: "love", 7: "love", 2: "money", 8: "money"}
SPHERE_HOUSES |= {6: "work", 10: "work"}
IN_SIGN = {
    "Ari": "в Овні",
    "Tau": "у Тельці",
    "Gem": "у Близнюках",
    "Can": "у Раку",
    "Leo": "у Леві",
    "Vir": "у Діві",
    "Lib": "у Терезах",
    "Sco": "у Скорпіоні",
    "Sag": "у Стрільці",
    "Cap": "у Козерозі",
    "Aqu": "у Водолії",
    "Pis": "у Рибах",
}
POINTS = {
    "sun": "Сонце",
    "moon": "Місяць",
    "mercury": "Меркурій",
    "venus": "Венера",
    "mars": "Марс",
    "jupiter": "Юпітер",
    "saturn": "Сатурн",
    "uranus": "Уран",
    "neptune": "Нептун",
    "pluto": "Плутон",
    "lilith": "Ліліт",
    "asc": "Асцендент",
    "mc": "MC",
}


@cache
def texts() -> dict:
    return json.loads((DATA / "archetypes.json").read_text("utf-8"))


@cache
def _shadow_signs() -> dict:
    return json.loads((DATA / "shadow_signs.json").read_text("utf-8"))


def place_name(place: Place) -> str:
    return " і ".join(texts()[a]["name"] for a in place.archetypes)


def where(chart: Chart, point: str) -> str:
    text = f"{POINTS[point]} {IN_SIGN[chart.sign(point)]}"
    return f"{text} ({chart.houses[point]} дім)" if point in chart.houses else text


def reason_points(reasons: tuple[Reason, ...], limit: int = 3) -> list[str]:
    """Планети й точки, що дали архетипу найбільше балів."""
    sums: dict[str, float] = {}
    for r in reasons:
        sums[r.point] = sums.get(r.point, 0) + r.points
    return sorted(sums, key=lambda p: -sums[p])[:limit]


def figures(chart: Chart) -> dict[str, list[str]]:
    def show(*points: str) -> list[str]:
        return [where(chart, p) for p in dict.fromkeys(points) if p in chart.positions]

    shadow = show("mars", "lilith", *chart.in_house(8))
    if chart.has_time:
        shadow.append(f"8 дім {IN_SIGN[chart.cusp_signs[8]]}")
    return {
        "Персона": show("asc", "mc") if chart.has_time else show("sun"),
        "Тінь": shadow,
        "Аніма / Анімус": show("moon", "venus", "mars"),
        "Самість": show("jupiter", "neptune", "pluto", *chart.in_house(9, 10, 11, 12)),
    }


def first_sphere(chart: Chart) -> tuple[str, str] | None:
    """Сфера, з якої варто почати, і планета, що на неї вказує."""
    for planet in ("pluto", "saturn"):
        if sphere := SPHERE_HOUSES.get(chart.houses.get(planet, 0)):
            return sphere, planet
    return None


def sphere_order(chart: Chart) -> list[str]:
    first = first_sphere(chart)
    return sorted(SPHERES, key=lambda s: not first or s != first[0])


def facts(chart: Chart, places: list[Place]) -> dict:
    """Те, що бачить мовна модель: без імені, дати, часу й міста."""

    def describe(place: Place) -> dict:
        return {
            "архетип": place_name(place),
            "тінь": [texts()[a]["shadow"] for a in place.archetypes],
            "показники": [where(chart, p) for p in reason_points(place.reasons)],
        }

    return {
        "ключовий": describe(places[0]),
        "додаткові": [describe(p) for p in places[1:]],
        "фігури": figures(chart),
        "час народження відомий": chart.has_time,
    }


def ready_profile(chart: Chart, places: list[Place]) -> list[str]:
    key, *others = places
    data = texts()
    many = len(key.archetypes) > 1
    first = f"Твоя карта натякає на {'архетипи' if many else 'архетип'} «{place_name(key)}». "
    first += " ".join(data[a]["light"] for a in key.archetypes)
    first += " На це вказують " + ", ".join(where(chart, p) for p in reason_points(key.reasons))
    first += ". Перевір, що з цього відгукується."

    voices = [f"{data[a]['name']} {data[a]['voice']}" for p in others for a in p.archetypes]
    second = f"Поруч чути ще {'два голоси' if len(voices) == 2 else 'кілька голосів'}. "
    second += ". ".join(voices) + "."
    second += " Подумай, коли вони допомагають ключовому архетипу, а коли сперечаються з ним."

    third = " ".join(data[a]["shadow"] for a in key.archetypes)
    mars, lilith = chart.sign("mars"), chart.sign("lilith")
    signs = _shadow_signs()
    third += f" {where(chart, 'mars')} може підказувати, що {signs['mars'][mars]}."
    third += (
        f" {where(chart, 'lilith')} додає можливе приховане бажання: {signs['lilith'][lilith]}."
    )
    return [first, second, third]


def ready_questions(places: list[Place], sphere: str, turn: int = 0) -> list[str]:
    """Готовий набір: спершу питання ключового архетипу, на повтор беруться наступні."""
    names = [a for p in places for a in p.archetypes]
    return texts()[names[turn % len(names)]]["questions"][sphere]
