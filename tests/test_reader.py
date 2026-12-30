"""Читання балів зі скриншота: намальована діаграма замість чужих результатів."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

READER = Path(__file__).parents[1] / "survey" / "reader.js"
DRAW = """
const {readBars} = require(process.argv[1]);
const {scores, cut} = JSON.parse(process.argv[2]);
const width = 640, height = 440, data = new Uint8ClampedArray(width * height * 4).fill(255);
const box = (x0, y0, w, h, colour) => {
  for (let y = y0; y < y0 + h; y++) for (let x = x0; x < x0 + w; x++)
    if ((x - x0) % 21 !== 20) data.set(colour, (y * width + x) * 4);
};
scores.slice(0, cut).forEach((score, i) => {
  const colour = score < 12 ? [238, 130, 238] : score < 18 ? [70, 130, 180]
    : score < 24 ? [50, 205, 50] : [250, 128, 114];
  box(130, 20 + i * 32, 419, 25, [245, 245, 245]);
  box(130, 20 + i * 32, Math.min(419, Math.round((score - 6) * 17.46) + 3), 25, colour);
});
const found = readBars({data, width, height});
console.log(JSON.stringify(found?.scores?.map((s) => s.score) ?? null));
"""


def bars(scores, cut=12):
    asked = json.dumps({"scores": scores, "cut": cut})
    run = subprocess.run(
        ["node", "-e", DRAW, str(READER), asked], capture_output=True, text=True, check=True
    )
    return json.loads(run.stdout)


pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="потрібен Node.js")


@pytest.mark.parametrize(
    "scores",
    [
        [14, 13, 20, 13, 13, 15, 13, 17, 14, 16, 21, 18],
        [30, 6, 30, 6, 30, 6, 30, 6, 30, 6, 30, 6],
        [6, 7, 11, 12, 17, 18, 23, 24, 29, 30, 8, 6],
    ],
)
def test_reads_all_bars(scores):
    assert bars(scores) == scores


def test_refuses_a_cropped_chart():
    assert bars([20, 17, 18, 19, 21, 20, 27, 21, 22, 24, 22, 18], cut=10) is None
