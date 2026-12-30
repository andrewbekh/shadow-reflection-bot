"""Розбір надісланих відповідей. Дані вигадані."""

import pytest

from survey.read_replies import KEYS, read


def reply(**changes):
    chart = ",".join(f"{k}:{i / 10:.2f}" for i, k in enumerate(KEYS))
    fields = {
        "form": "hero",
        "try": "1",
        "time": "exact",
        "rule": "r",
        "key": "jester",
        "extra": "sage,magician",
    }
    fields |= {"off": "", "chart": chart, "test": ",".join(f"{k}:20" for k in KEYS)} | changes
    return "Привіт!\n[arch1;" + ";".join(f"{k}={v}" for k, v in fields.items()) + "]\nБувай"


def test_reads_every_reply_once_even_with_broken_lines():
    first, second = reply(), reply(time="unknown", key="sage,jester", extra="magician")
    people = read(first + first.replace(",", ",\n") + second)
    assert len(people) == 2
    assert people[0]["key"] == "Jester" and people[0]["additional"] == ["Sage", "Magician"]
    assert list(people[0]["ranking"])[0] == "Jester" and people[0]["test_result"]["Hero"] == 20
    assert people[0]["test"] == "hero"
    assert people[1]["tied_for_key"] == ["Sage", "Jester"]


@pytest.mark.parametrize(
    "change", [{"test": "hero:20"}, {"key": "x"}, {"test": ",".join(f"{k}:31" for k in KEYS)}]
)
def test_rejects_a_damaged_reply(change):
    with pytest.raises(ValueError):
        read(reply(**change))


def test_second_rule_is_optional():
    chart = ",".join(f"{k}:{-i / 10:.2f}" for i, k in enumerate(KEYS))
    old, new = read(reply() + reply(rule2="v", key2="innocent", off2="orphan", chart2=chart))
    assert "v2" not in old
    assert new["v2"]["key"] == ["Innocent"] == list(new["v2"]["ranking"])[:1]
    assert new["v2"]["key_if_time_is_off"] == ["Orphan"] and new["key"] == "Jester"


def short_reply(**changes):
    fields = {
        "form": "hero",
        "try": "1",
        "time": "exact",
        "test": ",".join(f"{k}:20" for k in KEYS),
    }
    fields |= {"rule": "r", "key": "jester", "place": "3", "rho": "-0.4"}
    fields |= {"stable": "no", "rule2": "v", "key2": "hero", "place2": "1", "rho2": "0.5"}
    fields |= {"stable2": "unknown"} | changes
    return "[arch2;" + ";".join(f"{k}={v}" for k, v in fields.items()) + "]"


def test_reads_the_short_reply_next_to_an_old_one():
    old, new = read(reply() + short_reply())
    assert "ranking" in old and "ranking" not in new
    assert (new["key"], new["place_of_test_leader"], new["rank_correlation"]) == ("Jester", 3, -0.4)
    assert new["key_stable_if_time_is_off"] is False
    assert new["v2"]["key"] == ["Hero"] and new["v2"]["key_stable_if_time_is_off"] is None


@pytest.mark.parametrize("change", [{"place": "13"}, {"rho2": "1.4"}])
def test_rejects_an_impossible_comparison(change):
    with pytest.raises(ValueError):
        read(short_reply(**change))
