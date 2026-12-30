"""Надіслані відповіді -> JSON у форматі validation/predictions.json.

python -m survey.read_replies replies.txt > survey-results.json
"""

import json
import re
import sys

KEYS = (
    "innocent orphan hero caregiver seeker rebel lover creator ruler magician sage jester".split()
)
REPLY = re.compile(r"\[arch1;(.*?)\]", re.S)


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


def read(text: str) -> list[dict]:
    """Усі відповіді з тексту, без повторів."""
    people = []
    for body in REPLY.findall(text):
        fields = dict(part.split("=", 1) for part in re.sub(r"\s", "", body).split(";"))
        chart, test = _numbers(fields["chart"], float), _numbers(fields["test"], int)
        if not all(6 <= score <= 30 for score in test.values()):
            raise ValueError("бал тесту поза межами 6-30")
        keys = _names(fields["key"])
        order = sorted(chart, key=lambda k: (-chart[k], k.capitalize() not in keys))
        person = {
            "key": keys[0],
            "tied_for_key": keys if len(keys) > 1 else [],
            "additional": _names(fields["extra"]),
            "ranking": {k.capitalize(): chart[k] for k in order},
            "test_result": {k.capitalize(): v for k, v in test.items()},
            "time_certainty": fields["time"],
            "key_if_time_is_off": _names(fields["off"]),
            "test": fields.get("form", "unknown"),
            "attempts": int(fields["try"]),
            "bot_rule": fields["rule"],
        }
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
