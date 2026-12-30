"""Надіслані відповіді -> JSON у форматі validation/predictions.json.

python -m survey.read_replies replies.txt > survey-results.json
"""

import json
import re
import sys

KEYS = (
    "innocent orphan hero caregiver seeker rebel lover creator ruler magician sage jester".split()
)
# arch1 містить повні ряди балів карти, arch2 лише порівняння з тестом.
REPLY = re.compile(r"\[arch([12]);(.*?)\]", re.S)


def _numbers(text: str, kind: type) -> dict:
    found = dict(pair.split(":") for pair in text.split(","))
    if set(found) != set(KEYS):
        raise ValueError("не всі 12 архетипів")
    return {k: kind(v) for k, v in found.items()}


def _names(text: str) -> list[str]:
    names = [n for n in text.split(",") if n]
    if not set(names) <= set(KEYS):
        raise ValueError("невідомий архетип")
    return [n.capitalize() for n in names]


def _compared(fields: dict, rule: str) -> dict:
    """Порівняння карти з тестом, пораховане на сторінці."""
    place, rho, stable = (fields[name + rule] for name in ("place", "rho", "stable"))
    if not 1 <= int(place) <= 12 or not -1 <= float(rho) <= 1:
        raise ValueError("місце або кореляція поза межами")
    return {
        "place_of_test_leader": int(place),
        "rank_correlation": float(rho),
        "key_stable_if_time_is_off": {"yes": True, "no": False, "unknown": None}[stable],
    }


def read(text: str) -> list[dict]:
    """Усі відповіді з тексту, без повторів."""
    people = []
    for version, body in REPLY.findall(text):
        fields = dict(part.split("=", 1) for part in re.sub(r"\s", "", body).split(";"))
        test = _numbers(fields["test"], int)
        if not all(6 <= score <= 30 for score in test.values()):
            raise ValueError("бал тесту поза межами 6-30")
        keys = _names(fields["key"])
        person = {
            "key": keys[0],
            "tied_for_key": keys if len(keys) > 1 else [],
            "additional": _names(fields.get("extra", "")),
            "test_result": {k.capitalize(): v for k, v in test.items()},
            "time_certainty": fields["time"],
            "test": fields.get("form", "unknown"),
            "attempts": int(fields["try"]),
            "bot_rule": fields["rule"],
        }
        if version == "2":
            person |= _compared(fields, "")
            person["v2"] = {
                "key": _names(fields["key2"]),
                "rule": fields["rule2"],
                **_compared(fields, "2"),
            }
        else:
            chart = _numbers(fields["chart"], float)
            order = sorted(chart, key=lambda k: (-chart[k], k.capitalize() not in keys))
            person["ranking"] = {k.capitalize(): chart[k] for k in order}
            person["key_if_time_is_off"] = _names(fields["off"])
        if "chart2" in fields:
            second = _numbers(fields["chart2"], float)
            person["v2"] = {
                "key": _names(fields["key2"]),
                "ranking": {
                    k.capitalize(): second[k] for k in sorted(second, key=lambda k: -second[k])
                },
                "key_if_time_is_off": _names(fields["off2"]),
                "rule": fields["rule2"],
            }
        if person not in people:
            people.append(person)
    return people


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as file:
        found = read(file.read())
    result = {
        "note": "No birth data. The page showed the chart's archetypes only after the test "
        "scores were entered; attempts > 1 means the scores were changed afterwards.",
        "people": {f"w{i}": person for i, person in enumerate(found, 1)},
    }
    json.dump(result, sys.stdout, ensure_ascii=False, indent=1)
