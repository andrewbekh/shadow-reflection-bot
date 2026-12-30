"use strict";
/* Читає 12 балів зі скриншота результату «Тест на 12 архетипов». Усе відбувається в браузері.
   Бал читається двічі: за довжиною смуги (шкала 6-30) і за цифрами праворуч. Рядок певний, коли обидва збіглися. */
(function (root) {
const ROWS = 12, LOW = 6, HIGH = 30;
const GLYPH_W = 12, GLYPH_H = 18;
const median = (list) => [...list].sort((a, b) => a - b)[list.length >> 1];

/** Геометрія діаграми: ліва й права межі шкали, рядки й бал за довжиною смуги. null, якщо її не видно. */
function readBars({data, width: W, height: H}) {
  const at = (x, y) => (y * W + x) * 4;
  const vivid = (i) => Math.max(data[i], data[i + 1], data[i + 2]) - Math.min(data[i], data[i + 1], data[i + 2]) > 60;
  const light = (i) => data[i] * 0.3 + data[i + 1] * 0.59 + data[i + 2] * 0.11;
  const gap = Math.max(3, Math.round(W * 0.006));

  // Кольорові відрізки в кожному рядку пікселів, склеєні в прямокутники з однаковим початком і кінцем.
  let open = [];
  const blocks = [];
  for (let y = 0; y < H; y++) {
    const runs = [];
    for (let x = 0, start = -1, last = -1; x <= W; x++) {
      if (x < W && vivid(at(x, y))) { if (start < 0) start = x; last = x; }
      else if (start >= 0 && (x === W || x - last > gap)) { if (last - start >= 8) runs.push([start, last]); start = -1; }
    }
    const next = [];
    for (const [a, b] of runs) {
      const same = open.find((o) => Math.abs(o.a - a) <= 2 && Math.abs(o.b - b) <= 2 && o.y1 === y - 1);
      if (same) { same.y1 = y; next.push(same); } else { const o = {a, b, y0: y, y1: y}; blocks.push(o); next.push(o); }
    }
    open = next;
  }
  const tall = blocks.filter((o) => o.y1 - o.y0 >= 5);
  // Літери назв ліворуч теж кольорові й рівні, тому беремо групу з найбільшою площею.
  const area = (list) => list.reduce((n, o) => n + (o.b - o.a) * (o.y1 - o.y0), 0);
  let group = [];
  for (const seed of tall) {
    const size = seed.y1 - seed.y0;
    const like = tall.filter((o) => Math.abs(o.a - seed.a) <= 3 && Math.abs(o.y1 - o.y0 - size) <= Math.max(2, size * 0.2));
    if (area(like) > area(group)) group = like;
  }
  if (group.length < 5) return null;
  group.sort((p, q) => p.y0 - q.y0);

  const x0 = median(group.map((o) => o.a)), tallness = median(group.map((o) => o.y1 - o.y0 + 1));
  // На сайті крок рядків 32 при висоті смуги 25; рядки з майже порожньою смугою тут іще пропущені.
  const pitch = median(group.slice(1).map((o, i) => { const d = o.y0 - group[i].y0; return d / Math.max(1, Math.round(d / (tallness * 1.28))); }));
  // Тло беремо у проміжках між рядками, сіру доріжку шкали в самих рядках праворуч від смуг.
  const middles = group.map((o) => (o.y0 + o.y1) >> 1);
  const spaces = group.map((o) => Math.round(o.y1 + Math.max(2, (pitch - tallness) / 2))).filter((y) => y < H);
  const column = (x, rows) => rows.reduce((n, y) => n + light(at(x, y)), 0) / rows.length;
  const farthest = Math.max(...group.map((o) => o.b));
  let x1 = farthest;
  for (let x = farthest + 1; x < W && x - x1 <= gap; x++) {
    const rows = middles.flatMap((m) => [m - (tallness >> 2), m, m + (tallness >> 2)]);
    const off = Math.abs(column(x, rows) - column(x, spaces));
    if (off > 4 && off < 40) x1 = x;
  }
  const scale = x1 - x0 + 1;
  if (scale < 60) return null;

  // Рядки шкали: разом із тими, де смуги майже немає.
  const back = median(spaces.map((y) => column(x0 + (scale >> 1), [y])));
  const isRow = (y) => {
    let filled = 0, seen = 0;
    for (let x = x0; x <= x1; x += Math.max(1, scale >> 7)) { seen++; const i = at(x, y); if (vivid(i) || Math.abs(light(i) - back) > 4) filled++; }
    return filled / seen > 0.7;
  };
  // Заголовок над діаграмою теж сірий, але починається лівіше за шкалу.
  const starts = (y) => x0 <= gap + 1 || Math.abs(light(at(x0 - gap - 1, y)) - back) <= 4;
  let rows = [];
  const from = Math.max(0, Math.floor(group[0].y0 - pitch * ROWS)), to = Math.min(H - 1, Math.ceil(group.at(-1).y1 + pitch * ROWS));
  for (let y = from, start = -1; y <= to + 1; y++) {
    const on = y <= to && isRow(y);
    if (on && start < 0) start = y;
    if (!on && start >= 0) { if (Math.abs(y - start - tallness) <= Math.max(2, tallness * 0.25) && starts((start + y) >> 1)) rows.push([start, y - 1]); start = -1; }
  }
  // Смуга бала 6 завширшки кілька пікселів, та колір у неї є: шукаємо його вздовж лівої межі шкали.
  const tinted = (y) => {
    for (let x = Math.max(0, x0 - 1); x <= x0 + Math.max(1, scale * 0.008); x++) { const i = at(x, y); if (Math.max(data[i], data[i + 1], data[i + 2]) - Math.min(data[i], data[i + 1], data[i + 2]) > 25) return true; }
    return false;
  };
  const thin = [];
  for (let y = from, start = -1; y <= to + 1; y++) {
    const on = y <= to && tinted(y);
    if (on && start < 0) start = y;
    if (!on && start >= 0) { if (Math.abs(y - start - tallness) <= Math.max(3, tallness * 0.3)) thin.push([start, y - 1]); start = -1; }
  }
  // Кольорові смуги найточніші, решта лише заповнює пропуски.
  const all = group.map((o) => [o.y0, o.y1]);
  for (const row of [...rows, ...thin]) if (all.every((o) => row[1] < o[0] || row[0] > o[1])) all.push(row);
  rows = all.sort((p, q) => p[0] - q[0]);
  // Найдовший ряд смуг з однаковим кроком.
  let chain = [], best = [];
  for (const row of rows) {
    chain = chain.length && Math.abs(row[0] - chain.at(-1)[0] - pitch) <= Math.max(2, pitch * 0.35) ? [...chain, row] : [row];
    if (chain.length > best.length) best = chain;
  }
  // У дуже стиснутій картинці сіра доріжка зникає, тоді досить самих смуг.
  rows = best.length !== ROWS && group.length === ROWS ? group.map((o) => [o.y0, o.y1]) : best;
  if (rows.length !== ROWS) return {rows: rows.length};

  const scores = rows.map(([a, b]) => {
    const lines = [0.3, 0.5, 0.7].map((share) => {
      const y = Math.round(a + (b - a) * share);
      let end = x0 - 1;
      for (let x = x0; x <= x1 && x - end <= gap; x++) if (vivid(at(x, y))) end = x;
      return end - x0 + 1;
    });
    // На сайті смуга на 3 із 419 одиниць довша за рівно пропорційну.
    const exact = LOW + (HIGH - LOW) * (median(lines) / scale - 3 / 419), score = Math.max(LOW, Math.min(HIGH, Math.round(exact)));
    return {score, sure: Math.abs(exact - score) < 0.36};
  });
  // Якщо довжини не лягають на поділки, межі шкали знайдено хибно.
  return scores.filter((s) => s.sure).length < ROWS - 2 ? {rows: 0} : {x0, x1, rows, back, scores};
}

// Цифри

function normal(mask, w, x0, x1, y0, y1) {
  const out = new Float32Array(GLYPH_W * GLYPH_H), gw = x1 - x0 + 1, gh = y1 - y0 + 1;
  for (let j = 0; j < GLYPH_H; j++) for (let i = 0; i < GLYPH_W; i++) {
    const xa = x0 + i * gw / GLYPH_W, xb = x0 + (i + 1) * gw / GLYPH_W, ya = y0 + j * gh / GLYPH_H, yb = y0 + (j + 1) * gh / GLYPH_H;
    let sum = 0, n = 0;
    for (let y = Math.floor(ya); y < Math.max(yb, Math.floor(ya) + 1); y++) for (let x = Math.floor(xa); x < Math.max(xb, Math.floor(xa) + 1); x++) { sum += mask[y * w + x] || 0; n++; }
    out[j * GLYPH_W + i] = sum / n;
  }
  return {grid: out, ratio: gw / gh};
}

/** Окремі знаки: групи темних стовпців, кожна обрізана зверху й знизу. */
function glyphs(mask, w, h) {
  const found = [];
  for (let x = 0, start = -1; x <= w; x++) {
    let ink = false;
    if (x < w) for (let y = 0; y < h && !ink; y++) ink = mask[y * w + x] > 0.4;
    if (ink && start < 0) start = x;
    if (!ink && start >= 0) {
      let top = h, low = -1;
      for (let y = 0; y < h; y++) for (let i = start; i < x; i++) if (mask[y * w + i] > 0.4) { top = Math.min(top, y); low = Math.max(low, y); }
      found.push({x0: start, x1: x - 1, y0: top, y1: low, ...normal(mask, w, start, x - 1, top, low)});
      start = -1;
    }
  }
  const tallest = Math.max(0, ...found.map((g) => g.y1 - g.y0));
  return found.filter((g) => g.y1 - g.y0 >= tallest * 0.7 && g.y1 - g.y0 >= 5);
}

let samples;
/** Зразки цифр малюються шрифтами цього ж пристрою: ті самі має й скриншот. */
function digitSamples() {
  if (samples) return samples;
  samples = [];
  const canvas = document.createElement("canvas"), g = canvas.getContext("2d", {willReadFrequently: true});
  canvas.width = 60; canvas.height = 80;
  for (const font of ["system-ui", "Roboto", "Open Sans", "Helvetica Neue", "Arial", "Segoe UI", "Tahoma", "Noto Sans", "Onest", "sans-serif"])
    for (const weight of [400, 600, 700]) for (let digit = 0; digit < 10; digit++) {
      g.fillStyle = "#fff"; g.fillRect(0, 0, 60, 80);
      g.fillStyle = "#000"; g.font = `${weight} 60px ${font === "system-ui" || font === "sans-serif" ? font : `"${font}"`}`; g.textBaseline = "alphabetic"; g.fillText(digit, 8, 65);
      const {data} = g.getImageData(0, 0, 60, 80), mask = new Float32Array(4800);
      for (let i = 0; i < 4800; i++) mask[i] = 1 - data[i * 4] / 255;
      const [glyph] = glyphs(mask, 60, 80);
      if (glyph) samples.push({digit, ...glyph});
    }
  return samples;
}

function digitOf(glyph) {
  let best = null, least = Infinity;
  for (const s of digitSamples()) {
    let d = Math.abs(s.ratio - glyph.ratio) * 60;
    for (let i = 0; i < s.grid.length; i++) d += (s.grid[i] - glyph.grid[i]) ** 2;
    if (d < least) [best, least] = [s.digit, d];
  }
  return least < 45 ? best : null;
}

/** Числа праворуч від шкали; null там, де їх не видно або не розібрати. */
function readNumbers({data, width: W}, {x0, x1, rows, back}) {
  const scale = x1 - x0, from = x1 + 2, to = Math.min(W, Math.round(x1 + scale * 0.32));
  return rows.map(([a, b]) => {
    const w = to - from, h = b - a + 1;
    if (w < 8) return null;
    const mask = new Float32Array(w * h);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const i = ((a + y) * W + from + x) * 4;
      mask[y * w + x] = Math.min(1, Math.abs(data[i] * 0.3 + data[i + 1] * 0.59 + data[i + 2] * 0.11 - back) / 200);
    }
    const digits = glyphs(mask, w, h).slice(0, 2).map(digitOf);
    if (!digits.length || digits.includes(null)) return null;
    const number = Number(digits.join(""));
    return number >= LOW && number <= HIGH ? number : null;
  });
}

/** {scores: [{score, sure}], box} або {error: "none" | "rows"}. */
function readScores(image) {
  const bars = readBars(image);
  if (!bars) return {error: "none"};
  if (!bars.scores) return {error: "rows"};
  const numbers = readNumbers(image, bars);
  return {
    box: {x0: bars.x0, x1: bars.x1, y0: bars.rows[0][0], y1: bars.rows.at(-1)[1]},
    scores: bars.scores.map(({score, sure}, i) => ({score, sure: sure && numbers[i] === score, number: numbers[i]})),
  };
}

const api = {readBars, readScores};
root.Reader = api;
if (typeof module === "object") module.exports = api;
})(globalThis);
