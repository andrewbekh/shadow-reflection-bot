"""Сайт рахує в браузері: звіряємо його код із ботом на вигаданих картах. Потрібен Node.js."""

import json
import random
import re
import shutil
import subprocess
from datetime import date, time, timedelta
from pathlib import Path

import pytest

from bot.archetypes import gap, load_rule, top_archetypes
from bot.chart import NonexistentTime, birth_chart
from bot.messages import SUPPORT
from bot.profile import SPHERES, sphere_order

ROOT = Path(__file__).parent.parent
PLACES = [
    ("Europe/Kyiv", 50.45, 30.52),
    ("Europe/Kyiv", 46.48, 30.73),
    ("Europe/Warsaw", 52.23, 21.01),
    ("America/New_York", 40.71, -74.01),
    ("Asia/Tokyo", 35.69, 139.69),
    ("Australia/Sydney", -33.87, 151.21),
    ("Europe/Helsinki", 69.9, 27.0),  # за полярним колом
]


def births(count: int) -> list[dict]:
    rnd = random.Random(12)
    result = []
    for i in range(count):
        day = date(1930, 1, 1) + timedelta(days=rnd.randrange(28_000))
        tz, lat, lng = PLACES[i % len(PLACES)]
        at = f"{rnd.randrange(24):02}:{rnd.randrange(60):02}" if i % 4 else None
        result.append({"day": day.isoformat(), "at": at, "tz": tz, "lat": lat, "lng": lng})
    return result


def in_browser(people: list[dict]) -> list[dict | None]:
    run = subprocess.run(
        ["node", ROOT / "tests" / "site_check.js"],
        input=json.dumps(people),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(run.stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="немає Node.js")
def test_browser_matches_the_bot():
    people = births(210)
    same = 0
    for person, site in zip(people, in_browser(people), strict=True):
        at = person["at"] and time.fromisoformat(person["at"])
        day = date.fromisoformat(person["day"])
        try:
            chart = birth_chart(day, at, person["tz"], person["lat"], person["lng"])
        except NonexistentTime:
            assert site is None
            continue
        assert chart.positions.keys() == site["positions"].keys()
        for point, longitude in chart.positions.items():
            assert gap(longitude, site["positions"][point]) < 0.03, (person, point)
        places = top_archetypes(chart)
        same += (
            chart.houses == {p: h for p, h in site["houses"].items()}
            and [list(p.archetypes) for p in places] == site["places"]
            and sphere_order(chart) == [s["key"] for s in site["spheres"]]
        )
    # Планета просто на межі знака чи дому може дати інший текст, але це поодинокі випадки.
    assert same >= len(people) * 0.98


@pytest.mark.skipif(not shutil.which("node"), reason="немає Node.js")
def test_skipped_hour():
    skipped = {"day": "2003-03-30", "at": "03:30", "tz": "Europe/Kyiv", "lat": 50.45, "lng": 30.52}
    assert in_browser([skipped]) == [None]


def test_figures_are_complete():
    """Кожен написаний архетип має чотири фігури й пояснення для всіх своїх показників."""
    data = json.loads((ROOT / "bot" / "data" / "figures.json").read_text("utf-8"))
    assert data["archetypes"].keys() == load_rule()["archetypes"].keys()
    for name, own in data["archetypes"].items():
        assert own["spheres"].keys() == SPHERES.keys()
        assert all(len(set(questions)) == 5 for questions in own["spheres"].values()), name
        assert own["lead"] and len(own["points"]) == 5, name
        for figure in data["figures"]:
            assert own[figure]["text"] and len(own[figure]["questions"]) == 2, (name, figure)
        rule = load_rule()["archetypes"][name]
        assert own["evidence"].keys() == {
            *rule["planets"],
            *rule["signs"],
            *map(str, rule["houses"]),
        }


def test_support_contacts_match_the_bot():
    page = (ROOT / "site" / "index.html").read_text("utf-8")
    for contact in [*re.findall("<b>(.+?)</b>", SUPPORT), "findahelpline.com"]:
        assert contact in page
