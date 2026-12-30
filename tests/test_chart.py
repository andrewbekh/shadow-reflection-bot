from datetime import date, time

import pytest

from bot import archetypes
from bot.archetypes import load_baseline, load_rule, rule_hash, top_archetypes
from bot.chart import NonexistentTime, birth_chart, to_utc
from bot.profile import SPHERES, facts, figures, ready_profile, ready_questions, sphere_order, texts

KYIV = ("Europe/Kyiv", 50.45466, 30.5238)


def example(at=time(14, 30)):
    return birth_chart(date(1990, 6, 15), at, *KYIV)


def test_example_from_prd():
    chart = example()
    assert [p.archetypes for p in top_archetypes(chart)] == [
        ("innocent",),
        ("caregiver",),
        ("lover",),
    ]
    assert chart.sign("asc") == "Lib" and chart.sign("mc") == "Can"
    assert (chart.sign("mars"), chart.houses["mars"]) == ("Ari", 7)
    assert (chart.sign("lilith"), chart.houses["lilith"]) == ("Sco", 2)
    assert chart.in_house(8) == ["venus"]
    assert sphere_order(chart)[0] == "money"


def test_without_time_there_are_no_houses_or_angles():
    chart = example(None)
    assert not chart.houses and not {"asc", "mc"} & chart.positions.keys()
    text = str(facts(chart, top_archetypes(chart)))
    assert "дім" not in text and "Асцендент" not in text and "MC" not in text
    assert figures(chart)["Персона"] == ["Сонце у Близнюках"]


def test_sage_and_jester_share_a_place_without_time():
    places = top_archetypes(example(None), places=12)
    assert ("sage", "jester") in [p.archetypes for p in places]
    assert len(places) == 11


def test_moon_is_dropped_when_it_changes_sign_that_day():
    kept = [
        "moon" in birth_chart(date(1990, 6, day), None, *KYIV).positions for day in range(1, 29)
    ]
    # Місяць проходить знак приблизно за 2,3 дня.
    assert 10 <= kept.count(False) <= 14


def test_historical_time_zones():
    assert to_utc(date(1990, 6, 15), time(14, 30), "Europe/Kyiv")[0].hour == 10
    assert to_utc(date(2000, 1, 15), time(14, 30), "Europe/Kyiv")[0].hour == 12
    with pytest.raises(NonexistentTime):
        to_utc(date(2000, 3, 26), time(3, 30), "Europe/Kyiv")
    assert to_utc(date(2000, 10, 29), time(3, 30), "Europe/Kyiv")[1]


def test_rule_is_consistent_data():
    rule = load_rule()
    assert load_baseline()["rule"] == rule_hash(rule)
    assert rule["archetypes"].keys() == texts().keys()


def test_changed_rule_needs_new_baseline(monkeypatch):
    changed = {**load_rule(), "points": {"planet": 9, "sign": 2, "house": 2}}
    monkeypatch.setattr(archetypes, "load_rule", lambda: changed)
    with pytest.raises(RuntimeError):
        load_baseline.__wrapped__()


def test_ready_texts_cover_everything():
    for at in (time(14, 30), None):
        chart = example(at)
        places = top_archetypes(chart)
        profile = ready_profile(chart, places)
        assert len(profile) == 3 and all(profile)
        for sphere in SPHERES:
            sets = [tuple(ready_questions(places, sphere, turn)) for turn in range(3)]
            assert len(set(sets)) == 3 and all(len(s) == 4 for s in sets)
