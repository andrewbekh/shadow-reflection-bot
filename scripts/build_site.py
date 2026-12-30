"""Збирає сайт у dist/: сторінка з site/, дані й карти з bot/data і data/tarot, список міст.

Запуск: python -m scripts.build_site
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from geonamescache import GeonamesCache

from bot.cities import normalize
from bot.safety import crisis_pattern

ROOT = Path(__file__).parent.parent
DIST = ROOT / "dist"
ABROAD = 15_000  # менші міста за межами України не входять, щоб файл лишався невеликим
BIG = 100_000
_CYRILLIC = re.compile(r"[а-яіїєґё' ’ʼ.-]+", re.I)
_LATIN = re.compile(r"[a-zà-žḀ-ỿ' ’.-]+", re.I)


def city_rows() -> list[str]:
    cities = [
        c
        for c in GeonamesCache(min_city_population=500).get_cities().values()
        if c["countrycode"] == "UA" or c["population"] >= ABROAD
    ]
    rows = ["id,country,region,tz,lat,lng,big,names"]
    for c in sorted(cities, key=lambda c: -c["population"]):
        latin = c["countrycode"] == "UA" or c["population"] >= BIG
        names = {normalize(c["name"]): c["name"]}
        for name in c["alternatenames"]:
            if _CYRILLIC.fullmatch(name) or latin and _LATIN.fullmatch(name):
                names.setdefault(normalize(name), name)
        fields = [
            c["geonameid"],
            c["countrycode"],
            c["admin1code"] if c["countrycode"] in ("UA", "US") else "",
            c["timezone"],
            round(c["latitude"], 3),
            round(c["longitude"], 3),
            int(c["population"] >= BIG),
            "|".join(n.replace(",", " ") for key, n in names.items() if key),
        ]
        rows.append(",".join(map(str, fields)))
    return rows


def build(dist: Path = DIST) -> None:
    shutil.rmtree(dist, ignore_errors=True)
    shutil.copytree(ROOT / "site", dist)
    data = dist / "data"
    data.mkdir()
    for name in ("rule", "baseline", "archetypes", "shadow_signs", "figures"):
        shutil.copy(ROOT / "bot" / "data" / f"{name}.json", data)
    shutil.copytree(ROOT / "data" / "tarot", dist / "tarot", ignore=shutil.ignore_patterns("*.md"))
    # У JavaScript \w не бачить кирилиці, тому клас літер записано повністю.
    pattern = crisis_pattern().replace(r"\w", r"[\p{L}\p{N}_]")
    (data / "crisis.json").write_text(json.dumps({"pattern": pattern}, ensure_ascii=False), "utf-8")
    (data / "cities.csv").write_text("\n".join(city_rows()) + "\n", "utf-8")


if __name__ == "__main__":
    build()
    print(f"Готово: {DIST}")
