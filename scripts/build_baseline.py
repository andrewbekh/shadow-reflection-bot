"""Середні бали архетипів на випадкових картах: запускати після зміни rule.json."""

from __future__ import annotations

import json
import random
import statistics
from datetime import UTC, datetime, timedelta
from multiprocessing import Pool

from bot.archetypes import DATA, load_rule, raw_scores, rule_hash, total
from bot.chart import Chart, chart_at, without_time

CHARTS = 3000


def random_chart(seed: int) -> Chart:
    rng = random.Random(seed)
    moment = datetime(1950, 1, 1, tzinfo=UTC) + timedelta(minutes=rng.randrange(60 * 24 * 365 * 60))
    return chart_at(moment, rng.uniform(44, 52), rng.uniform(22, 40))


def averages(charts: list[Chart], rule: dict) -> dict[str, list[float]]:
    scores = [{a: total(r) for a, r in raw_scores(c, rule).items()} for c in charts]
    return {
        a: [
            round(statistics.mean(s[a] for s in scores), 9),
            round(statistics.pstdev([s[a] for s in scores]), 9),
        ]
        for a in rule["archetypes"]
    }


def main() -> None:
    rule = load_rule()
    with Pool() as pool:
        charts = pool.map(random_chart, range(CHARTS), chunksize=50)
    baseline = {
        "rule": rule_hash(rule),
        "charts": CHARTS,
        "with_time": averages(charts, rule),
        "no_time": averages([without_time(c, drop_moon=False) for c in charts], rule),
        "no_time_no_moon": averages([without_time(c, drop_moon=True) for c in charts], rule),
    }
    (DATA / "baseline.json").write_text(json.dumps(baseline, indent=1) + "\n", "utf-8")
    print(f"baseline.json оновлено, карт: {CHARTS}")


if __name__ == "__main__":
    main()
