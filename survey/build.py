"""Збирає сторінку збору в dist-survey/ із розрахунком і містами сайту (site/).

Запуск: python -m survey.build
"""

import json
import shutil
from pathlib import Path

from scripts.build_site import ROOT, city_rows

DIST = ROOT / "dist-survey"
DATA = ROOT / "bot" / "data"


def script_json(value) -> str:
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c")


def build(dist: Path = DIST) -> None:
    shutil.rmtree(dist, ignore_errors=True)
    dist.mkdir()
    page = (ROOT / "survey" / "page.html").read_text("utf-8")
    texts = json.loads((DATA / "archetypes.json").read_text("utf-8"))
    values = {
        "TEXTS": {k: {n: t[n] for n in ("name", "light", "shadow")} for k, t in texts.items()},
        "RULE": json.loads((DATA / "rule.json").read_text("utf-8")),
        "BASELINE": json.loads((DATA / "baseline.json").read_text("utf-8")),
        "RULE_V2": json.loads((ROOT / "survey" / "rule_v2.json").read_text("utf-8")),
    }
    for name, value in values.items():
        mark = f"/*{name}*/null"
        assert page.count(mark) == 1, name
        page = page.replace(mark, script_json(value))
    style = (ROOT / "shared" / "style.css").read_text("utf-8")
    assert page.count("/*STYLE*/") == 1
    page = page.replace("/*STYLE*/", style)
    (dist / "index.html").write_text(page, "utf-8")
    for source in ("core.js", "cities.js", "vendor/astronomy.browser.min.js"):
        shutil.copy(ROOT / "site" / source, dist)
    shutil.copy(ROOT / "survey" / "reader.js", dist)
    (dist / "cities.csv").write_text("\n".join(city_rows()) + "\n", "utf-8")


if __name__ == "__main__":
    build()
    print(f"Готово: {DIST}")
