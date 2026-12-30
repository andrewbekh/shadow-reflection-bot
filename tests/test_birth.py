from datetime import date, time

import pytest

from bot.birth import BadInput, parse
from bot.safety import looks_like_crisis

DAY = date(1990, 6, 15)


@pytest.mark.parametrize(
    ("text", "day", "at", "place"),
    [
        ("15.06.1990, 14:30, Київ", DAY, time(14, 30), "Київ"),
        ("15 червня 1990 о 14:30 Київ", DAY, time(14, 30), "Київ"),
        ("14:30, Днепр, 15 июня 1990", DAY, time(14, 30), "Днепр"),
        ("1990-06-15 Lviv", DAY, None, "Lviv"),
        ("15/06/1990 2:30 pm Warsaw, Poland", DAY, time(14, 30), "Warsaw, Poland"),
        ("народилася 15.06.1990, 7 год, м. Івано-Франківськ", DAY, time(7), "Івано-Франківськ"),
        ("14.30", None, time(14, 30), None),
        ("Одеса", None, None, "Одеса"),
    ],
)
def test_free_text(text, day, at, place):
    parsed = parse(text)
    assert (parsed.day, parsed.at, parsed.place) == (day, at, place)


@pytest.mark.parametrize("text", ["не знаю", "не знаю час", "час невідомий", "не пам'ятаю"])
def test_unknown_time(text):
    parsed = parse(text)
    assert parsed.no_time and parsed.place is None


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("31.02.1990", "date"),
        ("15.06.90", "year"),
        ("15.06.1990 25:70 Київ", "time"),
        ("15.06.1990 24:30 Київ", "time"),
        ("19901506", "date"),
    ],
)
def test_bad_input(text, problem):
    with pytest.raises(BadInput, match=problem):
        parse(text)


def test_cities(cities):
    assert cities.search("Київ")[0].tz == "Europe/Kyiv"
    assert cities.search("Дніпропетровськ") == cities.search("Дніпро, Україна")
    assert {c.country for c in cities.search("Донецьк")} == {"UA", "RU"}
    assert [c.country for c in cities.search("Варшава Польща")] == ["PL"]
    assert len(cities.search("Біла Церква")) == 2
    assert cities.search("Абракадабра") == []
    assert cities.describe(cities.search("Полтава")[0], "Полтава") == (
        "Полтава, Полтавська обл., Україна"
    )


@pytest.mark.parametrize(
    "text",
    [
        "не хочу жити",
        "Я не хочу більше жити",
        "хочу померти",
        "думаю про самогубство",
        "хочу вбити себе",
        "хочу убить себя",
        "покінчити з собою",
        "ріжу себе",
        "I want to die",
    ],
)
def test_crisis(text):
    assert looks_like_crisis(text)


@pytest.mark.parametrize("text", ["15.06.1990, 14:30, Київ", "хочу жити в Умані", "Суми", "привіт"])
def test_not_crisis(text):
    assert not looks_like_crisis(text)
