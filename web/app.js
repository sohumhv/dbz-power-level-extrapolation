"use strict";

const TOP = 10;
const SERIES = ["Dragon Ball Z", "DB + DBZ"];
const state = { series: SERIES[0], arc: "Androids", saga: null, all: false };
let data;

const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids);
  return node;
};
const short = (saga) => saga.replace(" Saga", "");

function formatPower(n) {
  for (const unit of ["", "K", "M", "B", "T", "Qa"]) {
    if (Math.abs(n) < 1000) return n.toLocaleString("en-US", { maximumFractionDigits: 1 }) + unit;
    n /= 1000;
  }
  return n.toLocaleString("en-US", { maximumFractionDigits: 1 }) + "Qi";
}

function chips(host, options, current, label, pick) {
  host.replaceChildren(...options.map((value) => {
    const button = el("button", { type: "button", textContent: label(value) });
    button.setAttribute("aria-pressed", String(value === current));
    button.addEventListener("click", () => {
      pick(value);
      state.all = false;
      render();
      // Re-rendering replaced the button, so put keyboard focus back on its successor
      [...host.children].find((c) => c.textContent === button.textContent)?.focus();
    });
    return button;
  }));
}

function rowsFor(sagaNames) {
  const best = new Map();
  for (const saga of sagaNames) {
    for (const row of data.sagas[saga] || []) {
      if (!row.obs) continue; // only fighters who actually fight on-page in that saga
      if (!best.has(row.n) || row.p > best.get(row.n).p) best.set(row.n, { ...row, saga });
    }
  }
  return [...best.values()].sort((a, b) => b.p - a.p);
}

function render() {
  const arcs = data.arcs.filter((a) => state.series !== SERIES[0] || a.series === "Dragon Ball Z");
  if (!arcs.some((a) => a.name === state.arc)) state.arc = arcs[0].name;
  const arc = arcs.find((a) => a.name === state.arc);
  if (!arc.sagas.includes(state.saga)) state.saga = null;

  chips($("series"), SERIES, state.series, (v) => v, (v) => { state.series = v; });
  chips($("arcs"), arcs.map((a) => a.name), state.arc, (v) => v, (v) => { state.arc = v; state.saga = null; });
  chips($("sagas"), [null, ...arc.sagas], state.saga, (v) => (v ? short(v) : "Whole arc"), (v) => { state.saga = v; });

  const rows = rowsFor(state.saga ? [state.saga] : arc.sagas);
  $("caption").textContent = state.saga
    ? `${state.saga}: ${rows.length} fighters. Bars use a logarithmic scale.`
    : `${arc.name} arc: each fighter's peak across its sagas. Bars use a logarithmic scale.`;

  // Log scale from just under the weakest to the strongest, so every bar stays visible
  const top = Math.log10(rows[0]?.p || 10);
  const floor = Math.log10(Math.max(rows[rows.length - 1]?.p || 1, 1)) - 0.5;
  $("ladder").replaceChildren(...(state.all ? rows : rows.slice(0, TOP)).map((row, i) => {
    const width = Math.max(4, (100 * (Math.log10(row.p) - floor)) / Math.max(top - floor, 0.1));
    const bar = el("div", { className: "bar" }, el("i"));
    bar.firstChild.style.width = `${Math.min(width, 100)}%`;
    const detail = state.saga ? row.f : `${row.f} · ${short(row.saga)}`;
    const picture = row.img
      ? el("img", { className: "portrait", src: row.img, alt: "", loading: "lazy" })
      : el("span", { className: "portrait" });
    return el("li", {},
      el("span", { className: "rank", textContent: i + 1 }),
      picture,
      el("div", { className: "who" }, el("b", { textContent: row.n }), el("small", { textContent: detail }), bar),
      el("span", { className: "power", textContent: formatPower(row.p) }));
  }));

  const more = $("more");
  more.hidden = rows.length <= TOP;
  more.textContent = state.all ? `Show top ${TOP}` : `Show all ${rows.length}`;
}

function renderStats() {
  const r = data.record;
  const tile = (big, text) => el("li", {}, el("b", { textContent: big }), el("span", { textContent: text }));
  $("stats").replaceChildren(
    tile(data.stats.sagas, "canon sagas covered"),
    tile(data.stats.fighters, "fighters ranked"),
    tile(`${r.correct} of ${r.total}`, "canon fights with the winner ranked stronger"),
    tile(`${r.post_correct} of ${r.post_total}`, "of those after Frieza, where no official numbers exist"),
  );
  $("record-summary").textContent =
    `The ladder is tested against every fair one-on-one result in the story: ${r.correct} of ${r.total} agree.`;
  $("record-misses-label").textContent = `The ${r.misses.length} exceptions, and why`;
  $("misses").replaceChildren(...r.misses.map((m) => el("tr", {},
    el("td", { textContent: `${m.arc} › ${short(m.saga)}` }),
    el("td", {}, el("b", { textContent: m.winner }), ` beat ${m.loser}`),
    el("td", { textContent: m.reason }))));
}

$("more").addEventListener("click", () => { state.all = !state.all; render(); });

fetch("data.json")
  .then((response) => {
    if (!response.ok) throw new Error(response.status);
    return response.json();
  })
  .then((json) => { data = json; renderStats(); render(); })
  .catch(() => { $("caption").textContent = "The ladder data could not be loaded. Try the interactive app above."; });
