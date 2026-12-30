"use strict";
/* Натальна карта й архетипи у браузері: те саме, що bot/chart.py, bot/archetypes.py і bot/profile.py.
   Планети: Astronomy Engine. Кути, доми Плацідус і середня Ліліт рахуються тут.
   tests/test_site.py звіряє результат із Kerykeion. */
(function (root) {
const A = root.Astronomy || require("./vendor/astronomy.browser.min.js");
const SIGNS = "Ari Tau Gem Can Leo Vir Lib Sco Sag Cap Aqu Pis".split(" ");
const PLANETS = "sun moon mercury venus mars jupiter saturn uranus neptune pluto".split(" ");
const RAD = Math.PI / 180;
const sin = x => Math.sin(x * RAD), cos = x => Math.cos(x * RAD), tan = x => Math.tan(x * RAD);
const asin = x => Math.asin(x) / RAD, atan2 = (y, x) => Math.atan2(y, x) / RAD;
const turn = x => ((x % 360) + 360) % 360;
const signOf = x => SIGNS[Math.floor(turn(x) / 30)];

// Час

const formats = {};
/** Місцевий час у поясі як «UTC-мілісекунди» з тими самими цифрами на годиннику. */
function wall(ms, tz) {
  const f = formats[tz] ||= new Intl.DateTimeFormat("en-US", {
    timeZone: tz, hourCycle: "h23", year: "numeric", month: "numeric", day: "numeric",
    hour: "numeric", minute: "numeric", second: "numeric",
  });
  const p = Object.fromEntries(f.formatToParts(ms).map(x => [x.type, Number(x.value)]));
  return Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second);
}

/** Усі моменти, коли годинник показував цей час: жодного, один або два (перший береться). */
function moments(day, at, tz) {
  const [y, m, d] = day.split("-").map(Number), [h, min] = at.split(":").map(Number);
  const local = Date.UTC(y, m - 1, d, h, min);
  const offsets = [-26, -3, 0, 3, 26].map(k => wall(local + k * 36e5, tz) - (local + k * 36e5));
  return [...new Set(offsets)].map(o => local - o).filter(t => wall(t, tz) === local).sort((a, b) => a - b);
}

/** Як moments, але час, пропущений через переведення стрілок, рахується за старим поясом. */
function momentOf(day, at, tz) {
  const found = moments(day, at, tz);
  if (found.length) return found[0];
  const local = Date.parse(`${day}T${at}:00Z`);
  return local - (wall(local - 864e5, tz) - (local - 864e5));
}

// Карта

function planetLongitude(name, time) {
  if (name === "sun") return A.SunPosition(time).elon;
  if (name === "moon") return A.EclipticGeoMoon(time).lon;
  return A.Ecliptic(A.GeoVector(name[0].toUpperCase() + name.slice(1), time, true)).elon;
}

/** Середній апогей Місяця, спроєктований на екліптику, як у Swiss Ephemeris. */
function meanLilith(time, nutation) {
  const T = time.tt / 36525;
  const moon = 218.3164477 + 481267.88123421 * T - 0.0015786 * T * T + T ** 3 / 538841;
  const anomaly = 134.9633964 + 477198.8675055 * T + 0.0087414 * T * T + T ** 3 / 69699;
  const node = 125.0445479 - 1934.1362891 * T + 0.0020754 * T * T + T ** 3 / 467441;
  const fromNode = moon - anomaly + 180 - node;
  return turn(node + atan2(sin(fromNode) * cos(5.1453964), cos(fromNode)) + nutation);
}

function ascendantAt(ra, lat, obliquity) {
  return turn(atan2(cos(ra), -(sin(ra) * cos(obliquity) + tan(lat) * sin(obliquity))));
}

/** Куспіди Плацідус: точка проходить частку своєї півдуги від меридіана.
    За полярним колом Плацідуса немає, тому, як і Kerykeion, беремо доми Порфирія. */
function cusps(ramc, lat, eps) {
  const mc = turn(atan2(sin(ramc), cos(ramc) * cos(eps)));
  let asc = ascendantAt(ramc, lat, eps);
  if (Math.abs(lat) >= 90 - eps) {
    if (turn(asc - mc) > 180) asc = turn(asc + 180);
    const arc = turn(asc - mc) / 3, rest = 60 - arc;
    return withOpposite({ 1: asc, 10: mc, 11: turn(mc + arc), 12: turn(mc + 2 * arc), 2: turn(asc + rest), 3: turn(asc + 2 * rest) });
  }
  const between = (share, diurnal) => {
    let ra = ramc + (diurnal ? share * 90 : 180 - share * 90);
    for (let i = 0; i < 100; i++) {
      const declination = Math.atan(sin(ra) * tan(eps)) / RAD;
      const shift = asin(Math.max(-1, Math.min(1, tan(lat) * tan(declination))));
      const next = diurnal ? ramc + share * (90 + shift) : ramc + 180 - share * (90 - shift);
      const done = Math.abs(next - ra) < 1e-9;
      ra = next;
      if (done) break;
    }
    return turn(atan2(sin(ra), cos(ra) * cos(eps)));
  };
  return withOpposite({ 1: asc, 10: mc, 11: between(1 / 3, true), 12: between(2 / 3, true), 2: between(2 / 3, false), 3: between(1 / 3, false) });
}

function withOpposite(c) {
  for (const n of [1, 2, 3]) c[n + 6] = turn(c[n] + 180);
  for (const n of [10, 11, 12]) c[n - 6] = turn(c[n] + 180);
  return c;
}

function chartAt(ms, lat, lng) {
  const time = A.MakeTime(new Date(ms));
  const tilt = A.e_tilt(time);
  const positions = Object.fromEntries(PLANETS.map(p => [p, turn(planetLongitude(p, time))]));
  positions.lilith = meanLilith(time, tilt.dpsi / 3600);
  const c = cusps(turn(A.SiderealTime(time) * 15 + lng), lat, tilt.tobl);
  positions.asc = c[1];
  positions.mc = c[10];
  const houses = {}, cuspSigns = {};
  for (let n = 1; n <= 12; n++) {
    cuspSigns[n] = signOf(c[n]);
    const width = turn(c[n % 12 + 1] - c[n]);
    for (const p of [...PLANETS, "lilith"]) if (turn(positions[p] - c[n]) < width) houses[p] = n;
  }
  return { positions, houses, cuspSigns, cusps: c, hasTime: true };
}

/** birth: {day: "1990-06-15", at: "14:30" або null, tz, lat, lng}. null, якщо такого часу не було. */
function birthChart({ day, at, tz, lat, lng }) {
  if (at) {
    const [ms] = moments(day, at, tz);
    return ms === undefined ? null : chartAt(ms, lat, lng);
  }
  const next = new Date(Date.parse(day + "T00:00Z") + 864e5).toISOString().slice(0, 10);
  const moon = ms => signOf(planetLongitude("moon", A.MakeTime(new Date(ms))));
  const { positions } = chartAt(momentOf(day, "12:00", tz), lat, lng);
  delete positions.asc;
  delete positions.mc;
  if (moon(momentOf(day, "00:00", tz)) !== moon(momentOf(next, "00:00", tz))) delete positions.moon;
  return { positions, houses: {}, cuspSigns: {}, hasTime: false };
}

// Архетипи. Правило й середні приходять із rule.json і baseline.json.

const RULERS = Object.fromEntries("mars venus mercury moon sun mercury venus mars jupiter saturn saturn jupiter".split(" ").map((p, i) => [SIGNS[i], p]));
const EXALTATIONS = { sun: "Ari", moon: "Tau", mercury: "Vir", venus: "Pis", mars: "Cap", jupiter: "Can", saturn: "Lib" };
const gap = (a, b) => Math.abs(turn(a - b + 180) - 180);

function strength(planet, chart, rule) {
  const k = rule.strength, pos = chart.positions, sign = p => signOf(pos[p]);
  let total = k.own_sign * (RULERS[sign(planet)] === planet) + k.exaltation * (EXALTATIONS[planet] === sign(planet));
  if (chart.hasTime) {
    const angles = { asc: pos.asc, mc: pos.mc, dsc: pos.asc + 180, ic: pos.mc + 180 };
    total += Math.max(...Object.entries(k.angles).map(([a, w]) => w * Math.max(0, 1 - gap(pos[planet], angles[a]) / k.angle_orb)));
    total += k.rules_ascendant * (RULERS[sign("asc")] === planet);
  }
  for (const other of ["sun", "moon", "mc"]) if (other in pos) total += k.rules_light_or_mc * (RULERS[sign(other)] === planet);
  for (const [other, weight] of Object.entries(rule.weights)) {
    if (other === planet || !(other in pos)) continue;
    for (const aspect of rule.aspects) {
      const off = Math.abs(gap(pos[planet], pos[other]) - aspect.angle);
      if (off < aspect.orb) total += k.aspect * aspect.weight * weight * (1 - off / aspect.orb);
    }
  }
  return total;
}

function rawScores(chart, rule) {
  const { weights, points } = rule, pos = chart.positions;
  const power = Object.fromEntries(PLANETS.filter(p => p in pos).map(p => [p, strength(p, chart, rule)]));
  return Object.fromEntries(Object.entries(rule.archetypes).map(([name, a]) => {
    const reasons = a.planets.filter(p => p in power)
      .map(p => ({ point: p, points: points.planet * weights[p] * power[p] * 2 / a.planets.length }));
    for (const p of Object.keys(weights).filter(p => p in pos)) {
      if (a.signs.includes(signOf(pos[p]))) reasons.push({ point: p, points: points.sign * weights[p] });
      if (a.houses.includes(chart.houses[p])) reasons.push({ point: p, points: points.house * weights[p] });
    }
    return [name, reasons];
  }));
}

/** Усі архетипи від найвиразнішого. На одному місці кілька архетипів лише за рівних балів. */
function rankArchetypes(chart, { rule, baseline }) {
  const reasons = rawScores(chart, rule);
  const base = baseline[chart.hasTime ? "with_time" : "moon" in chart.positions ? "no_time" : "no_time_no_moon"];
  const score = Object.fromEntries(Object.entries(reasons).map(([a, r]) =>
    [a, (r.reduce((sum, x) => sum + x.points, 0) - base[a][0]) / base[a][1]]));
  const places = [];
  for (const name of Object.keys(score).sort((a, b) => score[b] - score[a])) {
    const last = places.at(-1);
    if (last && Math.abs(score[last.archetypes[0]] - score[name]) < 1e-9) last.archetypes.push(name);
    else places.push({ archetypes: [name], score: score[name], reasons: reasons[name].filter(r => r.points) });
  }
  return places;
}

/** Три місця, ключове перше. */
const topArchetypes = (chart, data) => rankArchetypes(chart, data).slice(0, 3);

// Тексти

const SPHERES = { purpose: "Призначення й реалізація", love: "Стосунки та любов", money: "Гроші й безпека", work: "Самовираження в роботі" };
const SPHERE_HOUSES = { 1: "purpose", 9: "purpose", 5: "love", 7: "love", 2: "money", 8: "money", 6: "work", 10: "work" };
const IN_SIGN = Object.fromEntries("в Овні,у Тельці,у Близнюках,у Раку,у Леві,у Діві,у Терезах,у Скорпіоні,у Стрільці,у Козерозі,у Водолії,у Рибах".split(",").map((t, i) => [SIGNS[i], t]));
const POINTS = { sun: "Сонце", moon: "Місяць", mercury: "Меркурій", venus: "Венера", mars: "Марс", jupiter: "Юпітер", saturn: "Сатурн", uranus: "Уран", neptune: "Нептун", pluto: "Плутон", lilith: "Ліліт", asc: "Асцендент", mc: "MC" };

function where(chart, point) {
  const text = `${POINTS[point]} ${IN_SIGN[signOf(chart.positions[point])]}`;
  return point in chart.houses ? `${text} (${chart.houses[point]} дім)` : text;
}

function reasonPoints(reasons) {
  const sums = new Map();
  for (const r of [...reasons].sort((a, b) => b.points - a.points)) sums.set(r.point, (sums.get(r.point) || 0) + r.points);
  return [...sums.keys()].sort((a, b) => sums.get(b) - sums.get(a)).slice(0, 3);
}

function readyProfile(chart, places, { texts, shadowSigns }) {
  const [key, ...others] = places, own = key.archetypes.map(a => texts[a]);
  const voices = others.flatMap(p => p.archetypes).map(a => `${texts[a].name} ${texts[a].voice}`);
  const { mars, lilith } = chart.positions;
  return [
    `Твоя карта натякає на ${own.length > 1 ? "архетипи" : "архетип"} «${own.map(a => a.name).join(" і ")}». ${own.map(a => a.light).join(" ")}`
      + ` На це вказують ${reasonPoints(key.reasons).map(p => where(chart, p)).join(", ")}. Перевір, що з цього відгукується.`,
    `Поруч чути ще ${voices.length === 2 ? "два голоси" : "кілька голосів"}. ${voices.join(". ")}.`
      + " Подумай, коли вони допомагають ключовому архетипу, а коли сперечаються з ним.",
    `${own.map(a => a.shadow).join(" ")} ${where(chart, "mars")} може підказувати, що ${shadowSigns.mars[signOf(mars)]}.`
      + ` ${where(chart, "lilith")} додає можливе приховане бажання: ${shadowSigns.lilith[signOf(lilith)]}.`,
  ];
}

/** Планети й точки в домах або знаках фігури: за шаблоном методики. */
function figureFactors(chart, { figures, shadowSigns }) {
  const pos = chart.positions, phrases = figures.signs;
  const say = (point, phrase) => point in pos ? { point: where(chart, point), text: phrase } : null;
  const inHouses = (...houses) => PLANETS.filter(p => houses.includes(chart.houses[p])).map(p => POINTS[p]);
  const sign = p => pos[p] === undefined ? "" : signOf(pos[p]);
  const list = (title, planets) => planets.length ? { point: title, text: planets.join(", ") } : null;
  return Object.fromEntries(Object.entries({
    persona: chart.hasTime ? [say("asc", phrases.asc[sign("asc")]), { point: where(chart, "mc"), text: "напрям, у якому тебе бачать на людях" }]
      : [say("sun", phrases.sun_persona)],
    shadow: [say("mars", shadowSigns.mars[sign("mars")]), say("lilith", "можливе приховане бажання: " + shadowSigns.lilith[sign("lilith")]),
      chart.hasTime && list(`8 дім ${IN_SIGN[chart.cuspSigns[8]]}`, inHouses(8).length ? inHouses(8) : ["планет тут немає"])],
    soul: [say("moon", phrases.moon[sign("moon")]), say("venus", phrases.venus[sign("venus")])],
    self: [say("jupiter", phrases.jupiter[sign("jupiter")]), list("У домах 9–12", inHouses(9, 10, 11, 12)),
      !chart.hasTime && say("neptune", "спільний для твого покоління"), !chart.hasTime && say("pluto", "спільний для твого покоління")],
  }).map(([key, rows]) => [key, rows.filter(Boolean)]));
}

/** Чому карта вказує на архетип: найвагоміші планети й точки та те, що в них збіглося з ним. */
function evidence(chart, place, name, { rule, figures }) {
  const own = rule.archetypes[name], say = figures.archetypes[name].evidence;
  return reasonPoints(place.reasons).map(p => ({
    point: where(chart, p),
    text: [own.planets.includes(p) && say[p], own.signs.includes(signOf(chart.positions[p])) && say[signOf(chart.positions[p])],
      own.houses.includes(chart.houses[p]) && say[chart.houses[p]]].filter(Boolean).join("; "),
  }));
}

function readySpheres(chart, places, { texts }) {
  const planet = ["pluto", "saturn"].find(p => SPHERE_HOUSES[chart.houses[p]]);
  const first = planet && SPHERE_HOUSES[chart.houses[planet]];
  const names = places.flatMap(p => p.archetypes);
  return {
    start: planet ? { sphere: SPHERES[first], planet: POINTS[planet] } : null,
    spheres: Object.keys(SPHERES).sort((a, b) => (b === first) - (a === first))
      .map(key => ({ key, name: SPHERES[key], sets: names.map(a => texts[a].questions[key]) })),
  };
}

const api = { moments, birthChart, rankArchetypes, topArchetypes, readyProfile, readySpheres, figureFactors, evidence, signOf };
root.Shadow = api;
if (typeof module === "object") module.exports = api;
})(globalThis);
