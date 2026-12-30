"use strict";
const $ = id => document.getElementById(id);
const STORE = "shadow-reflection";
const STEPS = ["Ситуація", "Почуття", "Що приховую", "Маленький крок"];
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

async function post(path, data) {
  let response;
  try {
    response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
  } catch {
    throw new Error("Сайт не відповідає. Перевір, чи він досі запущений.");
  }
  if (response.ok) return response;
  const problem = await response.json().catch(() => ({}));
  throw Object.assign(new Error(problem.error || "Щось пішло не так. Спробуй ще раз."), { field: problem.field });
}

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
  let found;
  try {
    found = await (await fetch("/api/places?q=" + encodeURIComponent(query))).json();
  } catch {
    if (mine === search) showError("Сайт не відповідає. Перевір, чи він досі запущений.");
    return;
  }
  if (mine !== search) return;
  options = found;
  if (!found.length) {
    $("options").textContent = "Не знаходжу такого місця. Напиши назву в називному відмінку, наприклад «Київ». Для малого села підійде найближче місто.";
    return;
  }
  const chosen = found.find(p => p.id === preferred) || (found.length === 1 ? found[0] : null);
  $("options").append(...found.map(p => el("label", {},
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
  await findPlace(form.city);
}
$("sample").addEventListener("click", () => {
  showError("");
  fill({ day: "1990-06-15", at: "14:30", query: "Київ" });
});

$("birth").addEventListener("submit", async event => {
  event.preventDefault();
  showError("");
  if (!$("day").value) return showError("Вкажи дату народження повністю.", "day");
  if (!$("at").value && !$("notime").checked) return showError("Вкажи час або познач, що не знаєш його.", "at");
  clearTimeout(timer);
  if (!options.length) await findPlace();
  const picked = document.querySelector("[name=city]:checked");
  if (!picked) return showError(options.length ? "Обери одне місце зі списку." : "Вкажи місце народження.", "place");
  const query = $("place").value.trim();
  await calculate({
    day: $("day").value,
    at: $("notime").checked ? null : $("at").value,
    city: Number(picked.value),
    title: query.split(",")[0],
    query,
  });
});

async function calculate(form) {
  $("go").disabled = true;
  $("go").textContent = "Рахую карту…";
  try {
    result = await (await post("/api/result", form)).json();
    // Інша людина або інші дані: старі відповіді лишаються, бо прив'язані до тексту питання.
    if (JSON.stringify(form) !== JSON.stringify(state.form)) Object.assign(state, { form, turns: {}, tab: null });
    save();
    showResult();
  } catch (problem) {
    showForm();
    showError(problem.message, problem.field);
  } finally {
    $("go").disabled = false;
    $("go").textContent = "Показати мій архетип";
  }
}

function showForm() {
  $("result").hidden = true;
  $("start").hidden = false;
}

// Результат

const names = list => list.length < 2 ? list.join("") : list.slice(0, -1).join(", ") + " і " + list.at(-1);

function card(archetype) {
  const t = archetype.tarot;
  const face = el("img", { src: t.image, alt: t.alt });
  const caption = el("figcaption", {}, el("b", { textContent: archetype.name }));
  caption.append(el("span", { textContent: `Карта Таро: ${t.name}` }), el("p", { textContent: t.reason }));
  if (archetype.main) caption.append(el("p", { textContent: `Її тінь: ${t.shadow}` }));
  return el("figure", { className: archetype.main ? "key" : "" }, el("div", { className: "card" }, face), caption);
}

function showResult() {
  $("start").hidden = true;
  $("result").hidden = false;
  $("whose").textContent = result.birth;
  const main = result.archetypes.filter(a => a.main);
  $("headline").textContent = `Твоя карта натякає: ${names(main.map(a => a.name))}`;
  $("cards").replaceChildren(...result.archetypes.map(card));

  const titles = ["Ключовий архетип", "Інші голоси", "Тінь"];
  const warnings = [];
  if (!result.hasTime) warnings.push("Без часу народження результат орієнтовний: немає Асцендента й домів, а ключовий архетип часто виходить іншим.");
  if (result.repeatedHour) warnings.push("Тієї ночі годинник переводили назад, тож цей час був двічі. Тут узято перший із них.");
  $("profile").replaceChildren(
    ...result.profile.map((text, i) => el("div", {}, el("h2", { textContent: titles[i] }), el("p", { textContent: text }))),
    el("p", { className: "wide", textContent: [...warnings, "Це гіпотеза для роздумів, а не висновок про тебе. Відповідності між архетипами, Таро й картою є припущенням цього проєкту."].join(" ") }),
  );
  $("lead").textContent = "Чотири питання в кожній сфері ведуть від конкретної ситуації до маленького кроку."
    + (result.start ? ` Почни зі сфери «${result.start.sphere}»: на неї у твоїй карті вказує ${result.start.planet}.` : " Почни з тієї сфери, яка зараз важливіша.");
  $("note").textContent = "";
  if (!result.spheres.some(s => s.key === state.tab)) state.tab = result.spheres[0].key;
  showTabs();
  scrollTo(0, 0);
  $("headline").focus({ preventScroll: true });
}

const current = sphere => sphere.sets[(state.turns[sphere.key] || 0) % sphere.sets.length];

function showTabs() {
  $("tabs").replaceChildren(...result.spheres.map(sphere => {
    const on = sphere.key === state.tab;
    const tab = el("button", { type: "button", id: "tab-" + sphere.key, textContent: sphere.name, tabIndex: on ? 0 : -1 });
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
  const fields = current(sphere).map((question, i) => {
    const area = el("textarea", { id: "answer-" + i, value: state.answers[question] || "", placeholder: "Твоя відповідь" });
    area.addEventListener("input", () => {
      if (area.value.trim()) state.answers[question] = area.value;
      else delete state.answers[question];
      save();
    });
    area.addEventListener("change", () => checkCrisis(area));
    return el("label", { className: "q" }, el("span", { textContent: STEPS[i] || "" }), question, area);
  });
  const more = el("button", { type: "button", className: "second", textContent: "Інші питання" });
  more.addEventListener("click", () => {
    state.turns[sphere.key] = (state.turns[sphere.key] || 0) + 1;
    save();
    showQuestions();
    $("questions").focus();
  });
  $("questions").replaceChildren(...fields, more);
}

// Перевірка йде на цей самий комп'ютер. Якщо вона не вдалася, контакти внизу сторінки видно завжди.
async function checkCrisis(area) {
  if (!area.value.trim()) return;
  try {
    const { crisis } = await (await post("/api/check", { text: area.value.slice(0, 20000) })).json();
    if (!crisis || $("crisis")) return;
    const box = el("div", { id: "crisis" }, $("help").querySelector("p").cloneNode(true));
    box.setAttribute("role", "alert");
    area.closest("label").after(box);
  } catch { /* див. коментар вище */ }
}

// Файли

function download(blob, name) {
  const link = el("a", { href: URL.createObjectURL(blob), download: name });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10000);
}

$("pdf").addEventListener("click", async () => {
  $("note").textContent = "";
  try {
    const response = await post("/api/pdf", {
      title: `Архетипи: ${names(result.archetypes.map(a => a.name))}`,
      sections: result.spheres.map(s => ({ name: s.name, questions: current(s) })),
    });
    download(await response.blob(), "pytannia.pdf");
  } catch (problem) {
    $("note").textContent = problem.message;
  }
});

$("save").addEventListener("click", () => {
  const blocks = result.spheres.map(s => {
    const answered = [...new Set(s.sets.flat())].filter(q => state.answers[q]);
    return answered.length ? `${s.name}\n\n${answered.map(q => `${q}\n${state.answers[q]}`).join("\n\n")}` : "";
  }).filter(Boolean);
  if (!blocks.length) {
    $("note").textContent = "Поки немає жодної відповіді. Напиши хоча б одну, і її можна буде скачати.";
    return;
  }
  $("note").textContent = "";
  const head = `Мої відповіді для саморефлексії\nАрхетипи: ${names(result.archetypes.map(a => a.name))}`;
  download(new Blob(["\ufeff" + [head, ...blocks].join("\n\n\n") + "\n"], { type: "text/plain;charset=utf-8" }), "vidpovidi.txt");
});

// Дані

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
  location.reload();
});

$("rays").innerHTML = Array.from({ length: 16 }, (_, i) =>
  `<path transform="rotate(${i * 22.5} 452 214)" d="${i % 2 ? "M444 108l8-58 8 58z" : "M440 110c14-22-10-40 10-74 4 34 24 46 14 74z"}"/>`).join("");
load();
if (state.form) fill(state.form).then(() => calculate(state.form));
