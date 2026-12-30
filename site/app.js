"use strict";
const $ = id => document.getElementById(id);
const STORE = "shadow-reflection";
const STEPS = ["Ціль", "Реальність", "Дзеркало", "Варіанти", "Дія"];
// Весь стан сторінки. Живе лише в цьому браузері.
let state = { form: null, answers: {}, turns: {}, tab: null };
let result = null;
let options = [];

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

function load() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORE));
    if (saved && typeof saved === "object") state = { ...state, ...saved };
  } catch { /* пошкоджений запис або вимкнене сховище: починаємо з чистого */ }
}

function save() {
  try {
    localStorage.setItem(STORE, JSON.stringify(state));
  } catch {
    $("note").textContent = "Браузер не дає зберегти відповіді. Скачай їх, перш ніж закрити сторінку.";
  }
}

// Дані

async function getData(name) {
  const response = await fetch(`data/${name}.json`);
  if (!response.ok) throw new Error(name);
  return response.json();
}

const CONNECTION = "Не вдалося завантажити сторінку повністю. Перевір інтернет і онови її.";
const ready = (async () => {
  const [rule, baseline, texts, shadowSigns, figures, crisis, tarot] = await Promise.all(
    ["rule", "baseline", "archetypes", "shadow_signs", "figures", "crisis"].map(getData).concat(fetch("tarot/cards.json").then(r => r.json())));
  return { rule, baseline, texts, shadowSigns, figures, crisis: new RegExp(crisis.pattern, "iu"), tarot: tarot.cards };
})();
ready.catch(() => showError(CONNECTION));

let loaded = 0; // Скільки мегабайтів списку міст уже отримано.
const cities = (async () => {
  const response = await fetch("data/cities.csv");
  if (!response.ok) throw new Error("cities");
  const reader = response.body.getReader(), decoder = new TextDecoder();
  let text = "";
  for (let part; !(part = await reader.read()).done;) {
    text += decoder.decode(part.value, { stream: true });
    loaded += part.value.length / 1e6;
    if ($("wait")) $("wait").textContent = waiting();
  }
  return makeCities(text);
})();
cities.catch(() => {});
const waiting = () => `Завантажую список міст: ${loaded.toFixed(1).replace(".", ",")} з 3,7 МБ`;

// Форма

function showError(text, field) {
  $("error").textContent = text;
  for (const id of ["day", "at", "place"]) $(id).setAttribute("aria-invalid", id === field);
  if (field) $(field).focus();
}

let search = 0;
async function findPlace(preferred) {
  const query = $("place").value.trim();
  const mine = ++search;
  options = [];
  $("options").replaceChildren();
  if (query.length < 2) return;
  $("options").append(el("span", { id: "wait", textContent: waiting() }));
  let list;
  try {
    list = await cities;
  } catch {
    if (mine === search) { $("options").replaceChildren(); showError(CONNECTION); }
    return;
  }
  if (mine !== search) return;
  options = list.search(query);
  if (!options.length) {
    $("options").textContent = "Не знаходжу такого місця. Напиши назву в називному відмінку, наприклад «Київ». Для малого села чи містечка підійде найближче більше місто.";
    return;
  }
  const chosen = options.find(p => p.id === preferred) || (options.length === 1 ? options[0] : null);
  $("options").replaceChildren(...options.map(p => el("label", { className: "choice" },
    el("input", { type: "radio", name: "city", value: p.id, checked: p === chosen }), p.label)));
}

let timer;
$("place").addEventListener("input", () => {
  clearTimeout(timer);
  search++;
  options = [];
  $("options").replaceChildren();
  timer = setTimeout(findPlace, 350);
});
$("notime").addEventListener("change", () => { $("at").disabled = $("notime").checked; });

async function fill(form) {
  $("day").value = form.day;
  $("at").value = form.at || "";
  $("notime").checked = form.at === null;
  $("at").disabled = form.at === null;
  $("place").value = form.query;
  await findPlace(form.city?.id);
}
const KYIV = { id: 703448, title: "Київ", label: "Київ, Україна", tz: "Europe/Kyiv", lat: 50.45466, lng: 30.5238 };
const SAMPLES = {
  innocent: ["Невинний", "1996-03-20", "07:30"], orphan: ["Свій", "1996-03-10", "12:30"], hero: ["Герой", "1998-04-05", "12:30"],
  caregiver: ["Опікун", "1998-06-24", "13:30"], seeker: ["Шукач", "1999-12-08", "12:30"], rebel: ["Бунтар", "1997-02-12", "12:30"],
  lover: ["Коханець", "2000-05-04", "18:30"], creator: ["Творець", "1997-07-11", "07:30"], ruler: ["Правитель", "1994-01-04", "07:30"],
  magician: ["Маг", "1993-11-01", "18:30"], sage: ["Мудрець", "1995-06-20", "12:30"], jester: ["Блазень", "2001-06-20", "07:30"],
};
$("samples").append(...Object.entries(SAMPLES).map(([key, [name]]) => {
  const button = el("button", { type: "button", className: "pill", textContent: name });
  button.dataset.sample = key;
  return button;
}));
$("samples").addEventListener("click", event => {
  const sample = SAMPLES[event.target.dataset.sample];
  if (!sample) return;
  showError("");
  const form = { day: sample[1], at: sample[2], query: "Київ", city: KYIV };
  fill(form);
  calculate(form);
});

function dayProblem(day) {
  if (!day) return "Вкажи дату народження повністю.";
  const now = new Date(), [y, m, d] = day.split("-").map(Number);
  if (y < 1900 || new Date(y, m - 1, d) > now) return "Перевір рік: карта рахується для дат від 1900 року до сьогодні.";
  if (new Date(y + 18, m - 1, d) > now) return "Ці питання лише для дорослих, від 18 років.";
  return "";
}

$("birth").addEventListener("submit", async event => {
  event.preventDefault();
  showError("");
  const day = $("day").value, at = $("notime").checked ? null : $("at").value;
  if (dayProblem(day)) return showError(dayProblem(day), "day");
  if (at === "") return showError("Вкажи час або познач, що не знаєш його.", "at");
  clearTimeout(timer);
  if (!options.length) await findPlace();
  const picked = document.querySelector("[name=city]:checked");
  const city = picked && options.find(p => p.id === Number(picked.value));
  if (!city) return showError(options.length ? "Обери одне місце зі списку." : "Вкажи місце народження.", "place");
  await calculate({ day, at, query: $("place").value.trim(), city });
});

/** Описи ключового архетипу, а в рідкісному разі рівних балів двох. */
function describe(chart, places, data) {
  const factors = Shadow.figureFactors(chart, data);
  return {
    written: places[0].archetypes.map(a => {
      const own = data.figures.archetypes[a];
      return {
        name: data.texts[a].name, origin: own.origin, lead: own.lead, points: own.points, evidence: Shadow.evidence(chart, places[0], a, data),
        figures: Object.entries(data.figures.figures).map(([key, figure]) => ({ key, ...figure, ...own[key], factors: factors[key] })),
      };
    }),
  };
}

const MONTHS = "січня лютого березня квітня травня червня липня серпня вересня жовтня листопада грудня".split(" ");

async function calculate(form) {
  let data;
  try {
    data = await ready;
  } catch {
    return showError(CONNECTION);
  }
  const { day, at, city } = form;
  const chart = Shadow.birthChart({ day, at, tz: city.tz, lat: city.lat, lng: city.lng });
  if (!chart) {
    showForm();
    return showError("Такого часу того дня не було: годинник саме перевели вперед. Перевір час.", "at");
  }
  const places = Shadow.topArchetypes(chart, data);
  const [y, m, d] = day.split("-").map(Number);
  result = {
    birth: `${d} ${MONTHS[m - 1]} ${y}, ${at || "час невідомий"}, ${city.label}`,
    hasTime: chart.hasTime,
    repeatedHour: at && Shadow.moments(day, at, city.tz).length > 1,
    archetypes: places.flatMap((p, i) => p.archetypes.map(a => ({ name: data.texts[a].name, lead: data.figures.archetypes[a].lead, main: i === 0, tarot: data.tarot[a] }))),
    ...Shadow.readySpheres(chart, places, data),
    ...describe(chart, places, data),
  };
  const [first] = result.written;
  result.spheres.push({
    key: "figures", name: "Чотири фігури", steps: first.figures.map(f => f.name),
    sets: [0, 1].map(i => first.figures.map(f => f.questions[i])),
  });
  // Відповіді прив'язані до тексту питання, тому лишаються й після зміни даних.
  if (JSON.stringify(form) !== JSON.stringify(state.form)) Object.assign(state, { form, turns: {}, tab: null });
  save();
  showResult();
}

function showForm() {
  $("result").hidden = true;
  $("start").hidden = false;
}

// Результат

const names = list => list.length < 2 ? list.join("") : list.slice(0, -1).join(", ") + " і " + list.at(-1);

const image = t => el("img", { className: "card", src: "tarot/" + t.image, alt: t.alt, width: t.width, height: t.height });
const p = (textContent, className = "") => el("p", { textContent, className });
const rows = list => list.map(f => el("div", {}, el("dt", { textContent: f.point.replace(" (", ", ").replace(")", "") + (f.ours ? " *" : "") }), el("dd", { textContent: f.text })));

/** Ключовий архетип: ілюстрація й опис поруч. */
function keyTiles(archetype) {
  const t = archetype.tarot, own = result.written.find(w => w.name === archetype.name);
  const text = [p(own.lead), el("dl", {}, ...own.points.map(x => el("div", {}, el("dt", { textContent: x.title }), el("dd", { textContent: x.text })))), p(own.origin, "small")];
  return el("div", { className: "two" },
    el("div", { className: "tile soft peach picture" }, el("span", { className: "chip dark", textContent: "Таро: " + t.card_uk }), el("span", { className: "lift" }, image(t))),
    el("div", { className: "tile soft stack essence" }, el("h2", { textContent: archetype.name }), ...text));
}

function otherTile(archetype) {
  const t = archetype.tarot;
  return el("div", { className: "tile soft other" }, image(t),
    el("div", { className: "stack" }, p("поруч", "pixel"), el("h2", { textContent: archetype.name }), p(archetype.lead), p("Таро: " + t.card_uk, "small")));
}

const LOOKS = { persona: "tile soft", shadow: "tile soft dusk shadow", soul: "tile soft breathe soul", self: "tile arch" };
function figureTile(f) {
  const inside = [el("h3", { textContent: f.name }), p(f.about, "small"), p(f.text), ...(f.voice ? [p(`«${f.voice}»`, "voice")] : []),
    el("dl", {}, ...rows(f.factors)), ...(f.factors.some(x => x.ours) ? [p("* Це наше тлумачення. В авторів-астрологів ми його не знайшли.", "small")] : []), el("ul", {}, ...f.questions.map(q => el("li", { textContent: q })))];
  const framed = f.key === "shadow" || f.key === "soul";
  return framed ? el("div", { className: LOOKS[f.key] }, el("article", { className: "glass" }, ...inside)) : el("article", { className: LOOKS[f.key] }, ...inside);
}

function showResult() {
  $("start").hidden = true;
  $("result").hidden = false;
  $("whose").textContent = result.birth;
  const main = result.archetypes.filter(a => a.main);
  $("headline").replaceChildren(el("span", { className: "sunset", textContent: names(main.map(a => a.name)) }));
  const warnings = [];
  if (!result.hasTime) warnings.push("Без часу народження результат орієнтовний: немає Асцендента й домів, а ключовий архетип часто виходить іншим.");
  if (result.repeatedHour) warnings.push("Тієї ночі годинник переводили назад, тож цей час був двічі. Тут узято перший із них.");
  $("warnings").hidden = !warnings.length;
  $("warnings").replaceChildren(...warnings.map(w => p(w, "notice")));
  $("profile").replaceChildren(...main.map(keyTiles));
  $("others").replaceChildren(...result.archetypes.filter(a => !a.main).map(otherTile));
  $("figures").replaceChildren(...result.written.flatMap(w => [
    ...(result.written.length > 1 ? [el("h2", { textContent: w.name })] : []), el("div", { className: "figures" }, ...w.figures.map(figureTile))]));
  $("chart").querySelector("dl").replaceChildren(...result.written.flatMap(w => rows(w.evidence)));
  $("lead").textContent = "У кожній темі п'ять питань: від цілі до маленької дії."
    + (result.start ? ` Раджу почати з теми «${result.start.sphere}»: на неї у твоїй карті вказує ${result.start.planet}.` : " Почни з теми, яка зараз важливіша.");
  $("note").textContent = "";
  if (!result.spheres.some(s => s.key === state.tab)) state.tab = result.spheres[0].key;
  showTabs();
  scrollTo(0, 0);
  $("headline").focus({ preventScroll: true });
}

const turn = sphere => (state.turns[sphere.key] || 0) % sphere.sets.length;
const current = sphere => sphere.sets[turn(sphere)];
/** Питання про дію однакове в кількох наборів, тому поруч із текстом стоїть і перше питання набору. */
const answerKey = (set, question) => `${set[0]}|${question}`;

function showTabs() {
  $("tabs").replaceChildren(...result.spheres.map(sphere => {
    const on = sphere.key === state.tab;
    const tab = el("button", { type: "button", className: "pill", id: "tab-" + sphere.key, textContent: sphere.name, tabIndex: on ? 0 : -1 });
    tab.setAttribute("role", "tab");
    tab.setAttribute("aria-selected", on);
    tab.setAttribute("aria-controls", "questions");
    tab.addEventListener("click", () => { state.tab = sphere.key; save(); showTabs(); $("tab-" + sphere.key).focus(); });
    return tab;
  }));
  showQuestions();
}
$("tabs").addEventListener("keydown", event => {
  const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
  if (!step) return;
  const keys = result.spheres.map(s => s.key);
  $("tab-" + keys[(keys.indexOf(state.tab) + step + keys.length) % keys.length]).click();
});

function showQuestions() {
  const sphere = result.spheres.find(s => s.key === state.tab);
  $("questions").setAttribute("aria-labelledby", "tab-" + sphere.key);
  const set = current(sphere), fields = set.map((question, i) => {
    const key = answerKey(set, question);
    const area = el("textarea", { className: "field", id: "answer-" + i, value: state.answers[key] || "", placeholder: "Твоя відповідь" });
    area.addEventListener("input", () => {
      if (area.value.trim()) state.answers[key] = area.value;
      else delete state.answers[key];
      save();
    });
    area.addEventListener("change", () => checkCrisis(area));
    return el("label", { className: "q" }, el("span", { className: "pixel", textContent: (sphere.steps || STEPS)[i] || "" }), question,
      ...(!sphere.steps && i === 2 ? [p("Якщо людина справді тебе кривдить, злість на неї не є твоєю Тінню. Тоді важливо подбати про свою безпеку.", "small")] : []), area);
  });
  const more = el("button", { type: "button", className: "pill", textContent: "Інші питання" });
  more.addEventListener("click", () => {
    state.turns[sphere.key] = (state.turns[sphere.key] || 0) + 1;
    save();
    showQuestions();
    $("questions").focus();
  });
  $("questions").replaceChildren(...fields, more);
}

async function checkCrisis(area) {
  const { crisis } = await ready;
  if (!crisis.test(area.value) || $("crisis")) return;
  const box = el("div", { id: "crisis" }, $("help").querySelector("p").cloneNode(true));
  box.setAttribute("role", "alert");
  area.closest("label").after(box);
}

// Файли

const title = () => `Архетипи: ${names(result.archetypes.map(a => a.name))}`;

/** На claude.ai файли віддає сама платформа, на звичайному сайті браузер. */
const platform = window.claude ? window.claude.use("downloads").catch(() => null) : null;
platform?.then(downloads => {
  if (downloads) return;
  $("pdf").hidden = $("save").hidden = true;
  $("copy").hidden = false;
});

async function download(blob, filename) {
  if (platform) {
    const downloads = await platform;
    if (downloads) await downloads.save({ filename, data: blob }).catch(() => {});
    return;
  }
  const link = el("a", { href: URL.createObjectURL(blob), download: filename });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10000);
}

let pdfParts;
function loadPdfParts() {
  const script = new Promise((resolve, reject) => {
    document.head.append(el("script", { src: "vendor/jspdf.umd.min.js", onload: resolve, onerror: reject }));
  });
  const font = async name => {
    const bytes = new Uint8Array(await (await fetch(`fonts/${name}.ttf`)).arrayBuffer());
    let text = "";
    for (let i = 0; i < bytes.length; i += 8192) text += String.fromCharCode(...bytes.subarray(i, i + 8192));
    return btoa(text);
  };
  return Promise.all([font("pdf"), font("pdf-Bold"), script]);
}

/** Питання з лініями для відповідей, A4. */
async function questionsPdf() {
  const [regular, bold] = await (pdfParts ||= loadPdfParts());
  const pdf = new jspdf.jsPDF({ unit: "mm", format: "a4" });
  pdf.addFileToVFS("r.ttf", regular);
  pdf.addFont("r.ttf", "text", "normal");
  pdf.addFileToVFS("b.ttf", bold);
  pdf.addFont("b.ttf", "text", "bold");
  const left = 20, width = 170, bottom = 275;
  let y = 24;
  const room = height => { if (y + height > bottom) { pdf.addPage(); y = 24; } };
  const write = (text, size, style, after) => {
    pdf.setFont("text", style).setFontSize(size);
    const lines = pdf.splitTextToSize(text, width), step = size * 0.5;
    pdf.text(lines, left, y, { lineHeightFactor: step / (size * 0.3528) });
    y += lines.length * step + after;
  };
  write("Питання для саморефлексії", 18, "bold", 1);
  write(title(), 11, "normal", 7);
  pdf.setDrawColor(190);
  let number = 0;
  for (const sphere of result.spheres) {
    room(56);
    write(sphere.name, 14, "bold", 3);
    for (const question of current(sphere)) {
      room(42);
      write(`${++number}. ${question}`, 11, "normal", 0);
      for (let i = 0; i < 3; i++) pdf.line(left, y += 8, left + width, y);
      y += 12;
    }
    y += 3;
  }
  for (let page = 1; page <= pdf.getNumberOfPages(); page++) {
    pdf.setPage(page).setFont("text", "normal").setFontSize(8);
    pdf.text("Це запрошення до роздумів, а не діагноз чи порада.", 105, 287, { align: "center" });
  }
  return pdf.output("blob");
}

$("pdf").addEventListener("click", async () => {
  $("note").textContent = "";
  try {
    await download(await questionsPdf(), "pytannia.pdf");
  } catch {
    pdfParts = null;
    $("note").textContent = "Не вдалося зробити PDF. Перевір інтернет і спробуй ще раз.";
  }
});

function answersText(withOpen) {
  const blocks = result.spheres.map(s => {
    const list = s.sets.flatMap((set, i) => set.map(q => [q, state.answers[answerKey(set, q)] || ""]).filter(([, a]) => a || (withOpen && i === turn(s))));
    return list.length ? `${s.name}\n\n${list.map(([q, a]) => `${q}\n${a}`.trim()).join("\n\n")}` : "";
  }).filter(Boolean);
  return blocks.length ? [`Питання для саморефлексії\n${title()}`, ...blocks].join("\n\n\n") + "\n" : "";
}

$("save").addEventListener("click", () => {
  const text = answersText(false);
  $("note").textContent = text ? "" : "Поки немає жодної відповіді. Напиши хоча б одну, і її можна буде скачати.";
  if (text) download(new Blob(["\ufeff" + text], { type: "text/plain;charset=utf-8" }), "vidpovidi.txt");
});
$("copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(answersText(true));
    $("note").textContent = "Скопійовано. Встав текст у нотатки чи документ.";
  } catch {
    $("note").textContent = "Браузер не дозволив копіювання. Виділи текст і скопіюй вручну.";
  }
});

// Зміна й видалення

$("change").addEventListener("click", async () => {
  showForm();
  showError("");
  await fill(state.form);
  $("day").focus();
});
function askWipe(on) {
  $("wipe").hidden = on;
  $("sure").hidden = !on;
}
$("wipe").addEventListener("click", () => { askWipe(true); $("no").focus(); });
$("no").addEventListener("click", () => { askWipe(false); $("wipe").focus(); });
$("yes").addEventListener("click", () => {
  try { localStorage.removeItem(STORE); } catch { /* сховище вимкнене */ }
  state = { form: null, answers: {}, turns: {}, tab: null };
  result = null;
  options = [];
  $("birth").reset();
  $("at").disabled = false;
  $("options").replaceChildren();
  $("questions").replaceChildren();
  showError("");
  askWipe(false);
  showForm();
  scrollTo(0, 0);
});

load();
if (state.form) fill(state.form).then(() => calculate(state.form));
