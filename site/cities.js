"use strict";
/* Пошук міста за data/cities.csv: точна назва, а якщо такої немає, то за початком назви. */
(function (root) {
const UA_REGIONS = { "01": "Черкаська", "02": "Чернігівська", "03": "Чернівецька", "04": "Дніпропетровська", "05": "Донецька", "06": "Івано-Франківська", "07": "Харківська", "08": "Херсонська", "09": "Хмельницька", 10: "Кіровоградська", 13: "Київська", 14: "Луганська", 15: "Львівська", 16: "Миколаївська", 17: "Одеська", 18: "Полтавська", 19: "Рівненська", 21: "Сумська", 22: "Тернопільська", 23: "Вінницька", 24: "Волинська", 25: "Закарпатська", 26: "Запорізька", 27: "Житомирська" };
const MAX = 6;
const normalize = text => text.toLowerCase().replace(/['’ʼ`‘ʹ]/g, "").replace(/[-‐–—.,]/g, " ").trim().replace(/\s+/g, " ");

function makeCities(csv) {
  const [, ...lines] = csv.trim().split("\n");
  const byName = new Map(), byId = new Map(), codes = new Set();
  const all = lines.map(line => {
    const [id, country, region, tz, lat, lng, big, names] = line.split(",");
    const city = { id: Number(id), country, region, tz, lat: Number(lat), lng: Number(lng), big: big === "1", names: names.split("|") };
    city.norms = city.names.map(normalize);
    for (const n of new Set(city.norms)) byName.has(n) ? byName.get(n).push(city) : byName.set(n, [city]);
    byId.set(city.id, city);
    codes.add(country);
    return city;
  });
  const countries = new Map([["сша", "US"], ["usa", "US"], ["англія", "GB"], ["англия", "GB"], ["uk", "GB"]]);
  const title = new Intl.DisplayNames("uk", { type: "region" });
  for (const language of ["en", "ru", "uk"]) {
    const names = new Intl.DisplayNames(language, { type: "region" });
    for (const code of codes) countries.set(normalize(names.of(code)), code);
  }

  /** Велике місто поруч, щоб розрізнити однакові назви за кордоном. */
  function landmark(city) {
    if (city.big) return null;
    const squeeze = Math.cos(city.lat * Math.PI / 180);
    let best = null, least = Infinity;
    for (const c of all) {
      if (!c.big || c.country !== city.country) continue;
      const far = Math.hypot(c.lat - city.lat, (c.lng - city.lng) * squeeze);
      if (far < least) [best, least] = [c, far];
    }
    return best && best.names[0];
  }

  /** Назва для підказки: без російських літер і без обрізаних варіантів на кшталт «Полтав», якщо є кращі. */
  function nameFor(city, start) {
    const fit = city.names.filter((n, i) => city.norms[i].startsWith(start));
    const whole = fit.filter(n => !fit.some(other => other.length === n.length + 1 && other.startsWith(n)));
    return whole.find(n => !/[ыэъё]/i.test(n)) || fit[0];
  }

  function show(city, text) {
    const name = text[0].toUpperCase() + text.slice(1);
    const near = city.country === "UA" ? UA_REGIONS[city.region] && UA_REGIONS[city.region] + " обл."
      : city.country === "US" ? city.region : landmark(city) && "біля " + landmark(city);
    const label = [name, city.country === "UA" && city.region === "11" ? "АР Крим" : near, title.of(city.country)].filter(Boolean).join(", ");
    return { id: city.id, title: name, label, tz: city.tz, lat: city.lat, lng: city.lng };
  }

  /** До шести місць, найбільші першими: {id, title, label, tz, lat, lng}. */
  function search(query) {
    const [name, ...rest] = query.split(",");
    const typed = name.trim().replace(/\s+/g, " ");
    const country = rest.map(p => countries.get(normalize(p))).find(Boolean);
    const exact = (text, code) => (byName.get(normalize(text)) || []).filter(c => !code || c.country === code).slice(0, MAX).map(c => show(c, text));
    let found = exact(typed, country);
    const words = typed.split(" ");
    for (let cut = words.length - 1; cut > 0 && !found.length; cut--) {
      const code = countries.get(normalize(words.slice(cut).join(" ")));
      if (code) found = exact(words.slice(0, cut).join(" "), code);
    }
    const start = normalize(typed);
    if (found.length || start.length < 3) return found;
    for (const c of all) {
      if (country && c.country !== country) continue;
      if (c.norms.some(n => n.startsWith(start))) found.push(show(c, nameFor(c, start)));
      if (found.length === MAX) break;
    }
    return found;
  }

  return { search, get: (id, name) => byId.has(id) ? show(byId.get(id), name || byId.get(id).names[0]) : null };
}

root.makeCities = makeCities;
if (typeof module === "object") module.exports = makeCities;
})(globalThis);
