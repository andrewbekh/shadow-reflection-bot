// Рахує карти зі stdin тим самим кодом, що й сайт. Запускає tests/test_site.py.
const { readFileSync } = require("fs");
const { join } = require("path");
const S = require("../site/core.js");
const read = name => JSON.parse(readFileSync(join(__dirname, "../bot/data", name)));
const data = { rule: read("rule.json"), baseline: read("baseline.json"), texts: read("archetypes.json"), shadowSigns: read("shadow_signs.json"), figures: read("figures.json") };
console.log(JSON.stringify(JSON.parse(readFileSync(0)).map(birth => {
  const chart = S.birthChart(birth);
  if (!chart) return null;
  const places = S.topArchetypes(chart, data);
  return { ...chart, places: places.map(p => p.archetypes), ...S.readySpheres(chart, places, data) };
})));
