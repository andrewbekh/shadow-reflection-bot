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
