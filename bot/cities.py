"""Пошук міста без інтернету за базою GeoNames (українські, англійські та інші назви)."""

from __future__ import annotations

import math
import re
import sqlite3
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from babel import Locale

# Коди областей GeoNames: https://download.geonames.org/export/dump/admin1CodesASCII.txt
UA_REGIONS = {
    "01": "Черкаська обл.",
    "02": "Чернігівська обл.",
    "03": "Чернівецька обл.",
    "04": "Дніпропетровська обл.",
    "05": "Донецька обл.",
    "06": "Івано-Франківська обл.",
    "07": "Харківська обл.",
    "08": "Херсонська обл.",
    "09": "Хмельницька обл.",
    "10": "Кіровоградська обл.",
    "11": "АР Крим",
    "13": "Київська обл.",
    "14": "Луганська обл.",
    "15": "Львівська обл.",
    "16": "Миколаївська обл.",
    "17": "Одеська обл.",
    "18": "Полтавська обл.",
    "19": "Рівненська обл.",
    "21": "Сумська обл.",
    "22": "Тернопільська обл.",
    "23": "Вінницька обл.",
    "24": "Волинська обл.",
    "25": "Закарпатська обл.",
    "26": "Запорізька обл.",
    "27": "Житомирська обл.",
}
COUNTRY_ALIASES = {"сша": "US", "usa": "US", "англія": "GB", "англия": "GB", "uk": "GB"}
MAX_OPTIONS = 6


@dataclass(frozen=True)
class City:
    id: int
    name: str
    country: str
    region: str
    population: int
    tz: str
    lat: float
    lng: float


def normalize(text: str) -> str:
    text = re.sub(r"['’ʼ`‘ʹ]", "", text.casefold())
    return " ".join(re.sub(r"[-‐–—.,]", " ", text).split())


def build_index(path: Path) -> None:
    from geonamescache import GeonamesCache

    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_suffix(".tmp")
    draft.unlink(missing_ok=True)
    db = sqlite3.connect(draft)
    db.executescript(
        """
        CREATE TABLE city (id INTEGER PRIMARY KEY, name, country, region, population, tz, lat, lng);
        CREATE TABLE alias (norm TEXT, id INTEGER, PRIMARY KEY (norm, id)) WITHOUT ROWID;
        CREATE INDEX city_country ON city (country, population);
        """
    )
    for c in GeonamesCache(min_city_population=500).get_cities().values():
        key = c["geonameid"]
        db.execute(
            "INSERT INTO city VALUES (?,?,?,?,?,?,?,?)",
            (
                key,
                c["name"],
                c["countrycode"],
                c["admin1code"],
                c["population"],
                c["timezone"],
                c["latitude"],
                c["longitude"],
            ),
        )
        names = {normalize(n) for n in [c["name"], *c["alternatenames"]]} - {""}
        db.executemany("INSERT INTO alias VALUES (?,?)", [(n, key) for n in names])
    db.commit()
    db.close()
    draft.replace(path)


@cache
def _country_names() -> dict[str, str]:
    names = dict(COUNTRY_ALIASES)
    for language in ("en", "ru", "uk"):
        for code, title in Locale(language).territories.items():
            if len(code) == 2 and code.isalpha():
                names[normalize(title)] = code
    return names


def country_name(code: str) -> str:
    return Locale("uk").territories.get(code, code)


class Cities:
    def __init__(self, path: Path):
        if not path.exists():
            build_index(path)
        self._db = sqlite3.connect(path)

    def get(self, city_id: int) -> City | None:
        row = self._db.execute("SELECT * FROM city WHERE id = ?", (city_id,)).fetchone()
        return City(*row) if row else None

    def _find(self, name: str, country: str | None) -> list[City]:
        rows = self._db.execute(
            "SELECT city.* FROM alias JOIN city USING (id) WHERE norm = ?"
            " AND (? IS NULL OR country = ?) ORDER BY population DESC LIMIT ?",
            (normalize(name), country, country, MAX_OPTIONS),
        )
        return [City(*row) for row in rows]

    def search(self, query: str) -> list[City]:
        """Міста з такою назвою, найбільші першими. Країну можна додати після назви."""
        name, _, rest = query.partition(",")
        country = next(
            (c for p in rest.split(",") if (c := _country_names().get(normalize(p)))), None
        )
        if found := self._find(name, country):
            return found
        words = name.split()
        for cut in range(len(words) - 1, 0, -1):
            code = _country_names().get(normalize(" ".join(words[cut:])))
            if code and (found := self._find(" ".join(words[:cut]), code)):
                return found
        return []

    def describe(self, city: City, title: str | None = None) -> str:
        """Напр. «Біла Церква, Закарпатська обл., Україна». title: назва, як її написала людина."""
        parts = [title or city.name]
        if city.country == "UA":
            if city.region in UA_REGIONS:
                parts.append(UA_REGIONS[city.region])
        elif city.country == "US":
            parts.append(city.region)
        elif near := self._landmark(city):
            parts.append(f"біля {near}")
        return ", ".join([*parts, country_name(city.country)])

    def _landmark(self, city: City) -> str | None:
        if city.population >= 100_000:
            return None
        rows = self._db.execute(
            "SELECT name, lat, lng FROM city WHERE country = ? AND population >= 100000",
            (city.country,),
        ).fetchall()
        squeeze = math.cos(math.radians(city.lat))
        nearest = min(
            rows,
            key=lambda r: math.hypot(r[1] - city.lat, (r[2] - city.lng) * squeeze),
            default=None,
        )
        return nearest[0] if nearest else None
