// Timeline page: events as bars over their possible date range, zoomable, clickable.
"use strict";

const svg = document.getElementById("timeline");
const info = document.getElementById("info");
const NS = "http://www.w3.org/2000/svg";
const LABEL_W = 290, ROW_H = 22, AXIS_H = 30;
const DAY_MS = 86400000;
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

let events = [];
let selected = null;
// Visible time domain, in days since 1970 (proleptic Gregorian, like Python's ordinals)
const view = { d0: dayOf("1186-01-01"), d1: dayOf("1195-01-01") };

function dayOf(iso) {
  if (!iso) return null;
  const [y, m, d] = iso.split("-").map(Number);
  return Date.UTC(y, m - 1, d) / DAY_MS;
}

function el(tag, attrs, parent) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (parent) parent.appendChild(e);
  return e;
}

const plotW = () => svg.clientWidth - LABEL_W;
const x = day => LABEL_W + (day - view.d0) / (view.d1 - view.d0) * plotW();
const dayAtX = px => view.d0 + (px - LABEL_W) / plotW() * (view.d1 - view.d0);

function ticks() {
  const pxPerDay = plotW() / (view.d1 - view.d0);
  const out = [];
  const start = new Date(view.d0 * DAY_MS), end = view.d1;
  if (pxPerDay * 30 > 45) {           // months
    let y = start.getUTCFullYear(), m = start.getUTCMonth();
    for (;;) {
      const d = Date.UTC(y, m, 1) / DAY_MS;
      if (d > end) break;
      out.push({ d, label: m === 0 ? `${y}` : MONTHS[m], major: m === 0 });
      if (++m === 12) { m = 0; y++; }
    }
  } else {                            // years, thinned out if crowded
    const step = [1, 2, 5, 10, 25, 50, 100].find(s => pxPerDay * 365 * s > 45) || 100;
    let y = Math.ceil(start.getUTCFullYear() / step) * step;
    for (;; y += step) {
      const d = Date.UTC(y, 0, 1) / DAY_MS;
      if (d > end) break;
      out.push({ d, label: `${y}`, major: true });
    }
  }
  return out;
}

function draw() {
  svg.innerHTML = "";
  const h = AXIS_H + events.length * ROW_H + 10;
  svg.setAttribute("height", h);
  const W = svg.clientWidth;

  el("clipPath", { id: "plot" }, el("defs", {}, svg)).appendChild(
    el("rect", { x: LABEL_W, y: 0, width: plotW(), height: h }));

  for (const t of ticks()) {
    if (t.d < view.d0) continue;
    el("line", { x1: x(t.d), x2: x(t.d), y1: AXIS_H - 6, y2: h,
                 stroke: t.major ? "#bbb" : "#e4e4e4" }, svg);
    el("text", { x: x(t.d) + 2, y: AXIS_H - 10, "font-size": 11, fill: "#444" }, svg).textContent = t.label;
  }

  const plot = el("g", { "clip-path": "url(#plot)" }, svg);
  const farLeft = view.d0 - 1, farRight = view.d1 + 1;
  events.forEach((ev, i) => {
    const y = AXIS_H + i * ROW_H;
    const isSel = ev.id === selected;
    if (isSel) el("rect", { x: 0, y, width: W, height: ROW_H, fill: "#fff6d5" }, svg);
    const name = el("text", { x: 6, y: y + 15, "font-size": 12, class: "bar",
                              "font-weight": isSel ? "bold" : "normal" }, svg);
    name.textContent = ev.name.length > 42 ? ev.name.slice(0, 41) + "…" : ev.name;
    name.addEventListener("click", () => select(ev.id));

    const es = dayOf(ev.earliest_start), ls = dayOf(ev.latest_start);
    const ee = dayOf(ev.earliest_end), le = dayOf(ev.latest_end);
    const lo = es ?? farLeft, hi = (le ?? farRight - 1) + 1;
    const g = el("g", { class: "bar" }, plot);
    g.addEventListener("click", () => select(ev.id));
    el("rect", { x: x(lo), y: y + 4, width: Math.max(3, x(hi) - x(lo)), height: ROW_H - 8,
                 fill: "#cfe0f5", stroke: "#7aa0cc",
                 "stroke-dasharray": (es === null || le === null) ? "4 3" : "none" }, g);
    if (ls !== null && ee !== null && ls <= ee) {
      el("rect", { x: x(ls), y: y + 4, width: Math.max(3, x(ee + 1) - x(ls)), height: ROW_H - 8,
                   fill: "#2f62a3" }, g);
    }
    el("title", {}, g).textContent = `${ev.name}\n${ev.date_label}`;
  });
  el("line", { x1: LABEL_W, x2: LABEL_W, y1: 0, y2: h, stroke: "#999" }, svg);
}

async function select(id) {
  selected = id;
  draw();
  const res = await fetch(`/api/events/${id}`);
  const d = await res.json();
  const e = d.event;
  const fmt = v => v ?? "open";
  const stmts = d.statements.map(s => {
    const fictional = s.source.type.includes("fictional");
    return `<li${fictional ? ' class="disagree"' : ""}>${s.a.name} <b>${s.relation.replace("_", " ")}</b> ${s.b.name}
      <br><span class="muted">according to ${s.source.name} (trust ${s.source.trust})</span>
      ${s.note ? `<br><i>${s.note}</i>` : ""}</li>`;
  }).join("");
  const srcs = d.sources.map(s =>
    `<li><b>${s.name}</b><br><span class="muted">${s.type}, trust ${s.trust}</span>${s.note ? `<br>${s.note}` : ""}</li>`
  ).join("");
  info.innerHTML = `
    <h4>${e.name}</h4>
    <p>${e.date_label}${d.date_source ? ` <span class="muted">(date: ${d.date_source.name})</span>` : ""}</p>
    ${e.description ? `<p>${e.description}</p>` : ""}
    <p class="muted">Start between ${fmt(e.earliest_start)} and ${fmt(e.latest_start)}<br>
       End between ${fmt(e.earliest_end)} and ${fmt(e.latest_end)}</p>
    <h4>Statements (${d.statements.length})</h4><ul>${stmts || "<li>none</li>"}</ul>
    <h4>Sources (${d.sources.length})</h4><ul>${srcs}</ul>`;
}

// Zoom (wheel) and pan (drag)
svg.addEventListener("wheel", e => {
  if (e.offsetX < LABEL_W) return;  // let the page scroll over the labels
  e.preventDefault();
  const f = e.deltaY < 0 ? 1 / 1.25 : 1.25;
  const c = dayAtX(e.offsetX);
  const span = Math.min(365 * 300, Math.max(20, (view.d1 - view.d0) * f));
  const k = (c - view.d0) / (view.d1 - view.d0);
  view.d0 = c - k * span;
  view.d1 = view.d0 + span;
  draw();
}, { passive: false });

let drag = null;
svg.addEventListener("mousedown", e => { drag = { x: e.clientX, d0: view.d0, d1: view.d1 }; });
window.addEventListener("mousemove", e => {
  if (!drag) return;
  const dd = (e.clientX - drag.x) / plotW() * (drag.d1 - drag.d0);
  view.d0 = drag.d0 - dd;
  view.d1 = drag.d1 - dd;
  draw();
});
window.addEventListener("mouseup", () => { drag = null; });
window.addEventListener("resize", draw);

function fitToData() {
  const days = events.flatMap(e => [e.earliest_start, e.latest_start, e.earliest_end, e.latest_end])
    .filter(Boolean).map(dayOf);
  const lo = Math.min(...days), hi = Math.max(...days), pad = (hi - lo) * 0.03;
  view.d0 = lo - pad;
  view.d1 = hi + pad;
}

fetch("/api/events").then(r => r.json()).then(data => { events = data; fitToData(); draw(); });
