"""Три архетипи за натальною картою.

Увесь зміст правила (відповідності, ваги, орби) лежить у data/rule.json,
а середні для порівняння у data/baseline.json. Щоб замінити правило, зміни
rule.json і запусти `python -m scripts.build_baseline`; решта коду не чіпається.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from .chart import PLANETS, Chart

DATA = Path(__file__).parent / "data"
RULERS = {
    "Ari": "mars",
    "Tau": "venus",
    "Gem": "mercury",
    "Can": "moon",
    "Leo": "sun",
    "Vir": "mercury",
    "Lib": "venus",
    "Sco": "mars",
    "Sag": "jupiter",
    "Cap": "saturn",
    "Aqu": "saturn",
    "Pis": "jupiter",
}
EXALTATIONS = {
    "sun": "Ari",
    "moon": "Tau",
    "mercury": "Vir",
    "venus": "Pis",
    "mars": "Cap",
    "jupiter": "Can",
    "saturn": "Lib",
}
TIE = 1e-9


@dataclass(frozen=True)
class Reason:
    """Показник карти, який додав архетипу бали."""

    kind: str  # planet | sign | house
    point: str
    points: float


@dataclass(frozen=True)
class Place:
    """Місце в трійці. Кілька архетипів лише тоді, коли бали рівні."""

    archetypes: tuple[str, ...]
    reasons: tuple[Reason, ...]


@cache
def load_rule() -> dict:
    return json.loads((DATA / "rule.json").read_text("utf-8"))


def rule_hash(rule: dict) -> str:
    content = {k: v for k, v in rule.items() if not k.startswith("_")}
    return hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()[:16]


@cache
def load_baseline() -> dict:
    baseline = json.loads((DATA / "baseline.json").read_text("utf-8"))
    if baseline["rule"] != rule_hash(load_rule()):
        raise RuntimeError("rule.json змінено: запусти python -m scripts.build_baseline")
    return baseline


def gap(a: float, b: float) -> float:
    return abs((a - b + 180) % 360 - 180)


def _strength(planet: str, chart: Chart, rule: dict) -> float:
    k, pos = rule["strength"], chart.positions
    total = k["own_sign"] * (RULERS[chart.sign(planet)] == planet)
    total += k["exaltation"] * (EXALTATIONS.get(planet) == chart.sign(planet))
    if chart.has_time:
        angles = {
            "asc": pos["asc"],
            "mc": pos["mc"],
            "dsc": pos["asc"] + 180,
            "ic": pos["mc"] + 180,
        }
        total += max(
            weight * max(0, 1 - gap(pos[planet], angles[a]) / k["angle_orb"])
            for a, weight in k["angles"].items()
        )
        total += k["rules_ascendant"] * (RULERS[chart.sign("asc")] == planet)
    for other in ("sun", "moon", "mc"):
        if other in pos:
            total += k["rules_light_or_mc"] * (RULERS[chart.sign(other)] == planet)
    for other, weight in rule["weights"].items():
        if other == planet or other not in pos:
            continue
        for aspect in rule["aspects"]:
            off = abs(gap(pos[planet], pos[other]) - aspect["angle"])
            if off < aspect["orb"]:
                total += k["aspect"] * aspect["weight"] * weight * (1 - off / aspect["orb"])
    return total


def raw_scores(chart: Chart, rule: dict) -> dict[str, list[Reason]]:
    weights, points = rule["weights"], rule["points"]
    present = [p for p in weights if p in chart.positions]
    strength = {p: _strength(p, chart, rule) for p in PLANETS if p in chart.positions}
    result = {}
    for name, a in rule["archetypes"].items():
        reasons = [
            Reason("planet", p, points["planet"] * weights[p] * strength[p] * 2 / len(a["planets"]))
            for p in a["planets"]
            if p in strength
        ]
        for p in present:
            if chart.sign(p) in a["signs"]:
                reasons.append(Reason("sign", p, points["sign"] * weights[p]))
            if chart.houses.get(p) in a["houses"]:
                reasons.append(Reason("house", p, points["house"] * weights[p]))
        result[name] = reasons
    return result


def total(reasons: list[Reason]) -> float:
    return sum(r.points for r in reasons)


def baseline_key(chart: Chart) -> str:
    if chart.has_time:
        return "with_time"
    return "no_time" if "moon" in chart.positions else "no_time_no_moon"


def top_archetypes(chart: Chart, places: int = 3) -> list[Place]:
    """Ключовий архетип і два додаткові: ті, що найбільше вирізняються серед карт."""
    reasons = raw_scores(chart, load_rule())
    base = load_baseline()[baseline_key(chart)]
    z = {a: (total(r) - base[a][0]) / base[a][1] for a, r in reasons.items()}
    groups: list[list[str]] = []
    for name in sorted(z, key=lambda a: -z[a]):
        if groups and abs(z[groups[-1][0]] - z[name]) < TIE:
            groups[-1].append(name)
        else:
            groups.append([name])
    return [
        Place(
            tuple(g), tuple(sorted((r for r in reasons[g[0]] if r.points), key=lambda r: -r.points))
        )
        for g in groups[:places]
    ]
