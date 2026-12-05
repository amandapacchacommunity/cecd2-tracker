// Trends tab: how topics and votes developed over the council term.
// Charts are plain SVG, redrawn on resize and when the Trends tab opens.
(function () {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  // Fixed stacking order, bottom to top. Never reordered by size.
  const ORDER = ["Academics & Programs", "Equity & Inclusion", "Health & Safety",
                 "Operations & Facilities", "Governance & Admin", "Admissions & Enrollment"];
  const SHORT = { "Academics & Programs": "Academics", "Equity & Inclusion": "Equity",
                  "Health & Safety": "Health & Safety", "Operations & Facilities": "Operations",
                  "Governance & Admin": "Governance", "Admissions & Enrollment": "Admissions" };

  let R = [], catColor, mode = "cumulative";

  function s(tag, attrs, parent) {
    const n = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) n.setAttribute(k, v);
    if (parent) parent.append(n);
    return n;
  }
  const monthKey = d => d.slice(0, 7);
  const monthLabel = k => {
    const [y, m] = k.split("-").map(Number);
    return new Date(y, m - 1, 1).toLocaleDateString("en-US", { month: "short" }) + " '" + String(y).slice(2);
  };
  function monthsBetween(a, b) {
    const out = []; let [y, m] = a.split("-").map(Number); const [by, bm] = b.split("-").map(Number);
    while (y < by || (y === by && m <= bm)) { out.push(`${y}-${String(m).padStart(2, "0")}`); m++; if (m > 12) { m = 1; y++; } }
    return out;
  }
  const passed = r => r.result.startsWith("Passed");
  const pending = r => r.result.includes("pending") || r.yes === "";

  // ---------- tooltip ----------
  const tip = () => document.getElementById("tip");
  function showTip(html, x, y) {
    const t = tip(); t.innerHTML = html; t.hidden = false;
    const w = t.offsetWidth, h = t.offsetHeight;
    let left = x + 14, top = y + 14;
    if (left + w > window.innerWidth - 8) left = x - w - 14;
    if (top + h > window.innerHeight - 8) top = y - h - 14;
    t.style.left = Math.max(8, left) + "px"; t.style.top = Math.max(8, top) + "px";
  }
  const hideTip = () => { tip().hidden = true; };
  const esc = t => String(t).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  function openResolution(n) {
    hideTip();
    document.querySelector('nav.tabs button[data-tab="resolutions"]').click();
    let card = document.getElementById("r" + n);
    if (!card) {
      ["q", "f-impact", "f-category", "f-result"].forEach(id => { const e = document.getElementById(id); e.value = ""; });
      document.getElementById("q").dispatchEvent(new Event("input"));
      card = document.getElementById("r" + n);
    }
    if (card) { card.open = true; card.scrollIntoView({ behavior: "smooth", block: "center" }); }
  }

  // ---------- chart 1: topics over the term ----------
  function drawTopics() {
    const host = document.getElementById("chart-topics");
    host.replaceChildren();
    const W = host.clientWidth || 600, H = W < 520 ? 230 : 280;
    const m = { t: 10, r: W < 520 ? 92 : 120, b: 26, l: 28 };
    const months = monthsBetween(monthKey(R[0].date), monthKey(R[R.length - 1].date));
    const per = months.map(k => Object.fromEntries(ORDER.map(c => [c, R.filter(r => monthKey(r.date) === k && r.category === c).length])));
    const cum = []; per.forEach((p, i) => cum.push(Object.fromEntries(ORDER.map(c => [c, (i ? cum[i - 1][c] : 0) + p[c]]))));
    const data = mode === "cumulative" ? cum : per;
    const totals = data.map(d => ORDER.reduce((a, c) => a + d[c], 0));
    const maxY = Math.max(...totals);
    const step = maxY > 20 ? 10 : maxY > 8 ? 2 : 1;
    const top = Math.ceil(maxY / step) * step;
    const bw = Math.max(6, Math.min(26, (W - m.l - m.r) / months.length * 0.62));
    const pad = mode === "meeting" ? bw / 2 + 6 : 0;
    const x = i => m.l + pad + (i / (months.length - 1)) * (W - m.l - m.r - 2 * pad);
    const y = v => H - m.b - (v / top) * (H - m.t - m.b);
    const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img",
      "aria-label": mode === "cumulative" ? "Running total of resolutions by topic over time" : "Resolutions by topic each month" }, host);
    const defs = s("defs", {}, svg);
    defs.innerHTML = '<filter id="paperlift" x="-5%" y="-20%" width="110%" height="140%"><feDropShadow dx="0" dy="-1.5" stdDeviation="1.6" flood-color="#3a2a14" flood-opacity="0.22"/></filter>';

    for (let v = 0; v <= top; v += step) {
      s("line", { x1: m.l, x2: W - m.r, y1: y(v), y2: y(v), class: "grid" }, svg);
      s("text", { x: m.l - 6, y: y(v) + 3.5, "text-anchor": "end" }, svg).textContent = v;
    }
    const every = W < 520 ? 4 : 2;
    months.forEach((k, i) => {
      if (i % every === 0 || i === months.length - 1)
        s("text", { x: x(i), y: H - 8, "text-anchor": "middle" }, svg).textContent = monthLabel(k);
    });

    const surface = getComputedStyle(document.body).getPropertyValue("--paper").trim() || "#fff";
    if (mode === "cumulative") {
      const base = months.map(() => 0);
      ORDER.forEach(c => {
        const lower = base.slice();
        const upper = base.map((b, i) => b + data[i][c]);
        let d = `M${x(0)} ${y(upper[0])}`;
        for (let i = 1; i < months.length; i++) d += ` L${x(i)} ${y(upper[i])}`;
        for (let i = months.length - 1; i >= 0; i--) d += ` L${x(i)} ${y(lower[i])}`;
        s("path", { d: d + " Z", fill: catColor(c)[0], stroke: surface, "stroke-width": 2, "stroke-linejoin": "round", filter: "url(#paperlift)" }, svg);
        upper.forEach((u, i) => base[i] = u);
        // direct label at the right edge, when the layer is thick enough to read
        const last = months.length - 1, thick = y(lower[last]) - y(upper[last]);
        if (thick >= 11) {
          const t = s("text", { x: W - m.r + 8, y: (y(lower[last]) + y(upper[last])) / 2 + 4, class: "lbl" }, svg);
          t.textContent = `${SHORT[c]} ${data[last][c]}`;
        }
      });
    } else {
      months.forEach((k, i) => {
        let acc = 0;
        ORDER.forEach(c => {
          const n = data[i][c]; if (!n) return;
          s("rect", { x: x(i) - bw / 2, y: y(acc + n) + 1, width: bw, height: Math.max(1, y(acc) - y(acc + n) - 2), rx: 3,
                      fill: catColor(c)[0], filter: "url(#paperlift)" }, svg);
          acc += n;
        });
      });
    }

    // hover layer: nearest month
    const hair = s("line", { y1: m.t, y2: H - m.b, class: "hair", visibility: "hidden" }, svg);
    const hit = s("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, class: "hit" }, svg);
    function move(ev) {
      const pt = svg.getBoundingClientRect();
      const px = (ev.clientX - pt.left) * (W / pt.width);
      const i = Math.max(0, Math.min(months.length - 1, Math.round((px - m.l - pad) / (W - m.l - m.r - 2 * pad) * (months.length - 1))));
      hair.setAttribute("x1", x(i)); hair.setAttribute("x2", x(i)); hair.setAttribute("visibility", "visible");
      const voted = R.filter(r => monthKey(r.date) === months[i]);
      const rows = ORDER.filter(c => data[i][c]).slice().reverse().map(c =>
        `<div class="row"><span><i class="sw" style="--cat:${catColor(c)[0]}"></i>${SHORT[c]}</span><span>${data[i][c]}</span></div>`).join("");
      const head = mode === "cumulative" ? `${monthLabel(months[i])} · ${totals[i]} so far` : `${monthLabel(months[i])} · ${totals[i]} voted`;
      const v = voted.length ? `<div style="margin-top:6px;color:var(--muted)">This month: ${voted.map(r => "#" + r.number).join(", ")}</div>` : `<div style="margin-top:6px;color:var(--muted)">No votes this month</div>`;
      showTip(`<b>${head}</b>${rows || ""}${v}`, ev.clientX, ev.clientY);
    }
    hit.addEventListener("pointermove", move);
    hit.addEventListener("pointerdown", move);
    hit.addEventListener("pointerleave", () => { hair.setAttribute("visibility", "hidden"); hideTip(); });

    // legend + table view
    const lg = document.getElementById("topics-legend"); lg.replaceChildren();
    ORDER.slice().reverse().forEach(c => {
      const sp = document.createElement("span");
      sp.innerHTML = `<i class="sw" style="--cat:${catColor(c)[0]}"></i>${esc(c)}`; lg.append(sp);
    });
    document.getElementById("topics-sub").textContent = mode === "cumulative"
      ? `Running total of resolutions by topic, ${monthLabel(months[0])} to ${monthLabel(months[months.length - 1])}.`
      : "How many resolutions on each topic the council voted on each month.";
    const tbl = document.getElementById("topics-table");
    const rowsHtml = months.map((k, i) => totals[i] || mode === "cumulative"
      ? `<tr><td>${monthLabel(k)}</td>${ORDER.map(c => `<td class="n">${data[i][c]}</td>`).join("")}<td class="n"><b>${totals[i]}</b></td></tr>` : "").join("");
    tbl.innerHTML = `<div class="tablewrap"><table><thead><tr><th>Month</th>${ORDER.map(c => `<th>${esc(SHORT[c])}</th>`).join("")}<th>Total</th></tr></thead><tbody>${rowsHtml}</tbody></table></div>`;
  }

  // ---------- chart 2: vote margins ----------
  function drawMargins() {
    const host = document.getElementById("chart-margins");
    host.replaceChildren();
    const W = host.clientWidth || 600, H = 220;
    const m = { t: 12, r: 16, b: 26, l: 28 };
    const pts = R.filter(r => !pending(r));
    const months = monthsBetween(monthKey(R[0].date), monthKey(R[R.length - 1].date));
    const x = k => m.l + (months.indexOf(k) / (months.length - 1)) * (W - m.l - m.r);
    const y = v => H - m.b - (v / 12) * (H - m.t - m.b);
    const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img", "aria-label": "Yes votes per resolution over time" }, host);
    [0, 4, 8, 12].forEach(v => {
      s("line", { x1: m.l, x2: W - m.r, y1: y(v), y2: y(v), class: "grid" }, svg);
      s("text", { x: m.l - 6, y: y(v) + 3.5, "text-anchor": "end" }, svg).textContent = v;
    });
    s("line", { x1: m.l, x2: W - m.r, y1: y(7), y2: y(7), stroke: "var(--nys-gold)", "stroke-width": 2, "stroke-dasharray": "5 4" }, svg);
    const every = W < 520 ? 4 : 2;
    months.forEach((k, i) => { if (i % every === 0 || i === months.length - 1) s("text", { x: x(k), y: H - 8, "text-anchor": "middle" }, svg).textContent = monthLabel(k); });

    // spread dots that share a month and a yes count
    const seen = {};
    const surface = getComputedStyle(document.body).getPropertyValue("--paper").trim() || "#fff";
    pts.forEach(r => {
      const key = monthKey(r.date) + "|" + r.yes; const k = (seen[key] = (seen[key] || 0) + 1) - 1;
      const cx = x(monthKey(r.date)) + (k % 2 ? 1 : -1) * Math.ceil(k / 2) * 16, cy = y(Number(r.yes));
      const ok = passed(r);
      const dot = s("circle", { cx, cy, r: 5.5, fill: ok ? "var(--good)" : surface, stroke: ok ? surface : "var(--critical)", "stroke-width": ok ? 2 : 2.5 }, svg);
      const hit = s("circle", { cx, cy, r: 8.5, class: "hit", tabindex: 0, role: "button", "aria-label": `#${r.number}: ${r.title}. ${r.yes} yes, ${r.no} no, ${r.abstain} abstain. ${r.result}.` }, svg);
      const html = `<b>#${r.number} · ${ok ? "Passed" : "Failed"} ${r.yes}–${r.no}–${r.abstain}</b>${esc(r.title)}`;
      hit.addEventListener("pointerenter", e => { dot.setAttribute("r", 7); showTip(html, e.clientX, e.clientY); });
      hit.addEventListener("pointermove", e => showTip(html, e.clientX, e.clientY));
      hit.addEventListener("pointerleave", () => { dot.setAttribute("r", 5.5); hideTip(); });
      hit.addEventListener("click", () => openResolution(r.number));
      hit.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openResolution(r.number); } });
    });
  }

  // ---------- chart 3: topic threads ----------
  function drawThreads() {
    const host = document.getElementById("chart-threads");
    host.replaceChildren();
    const groups = {};
    R.forEach(r => (groups[r.subcategory] = groups[r.subcategory] || []).push(r));
    const threads = Object.entries(groups).filter(([, rs]) => rs.length > 1)
      .sort((a, b) => a[1][0].date.localeCompare(b[1][0].date));
    const W = host.clientWidth || 600, rowH = 40, narrow = W < 520;
    const labelW = narrow ? 0 : 150, top = narrow ? 18 : 8;
    const H = top + threads.length * (rowH + (narrow ? 14 : 0)) + 24;
    const m = { l: labelW + 12, r: 18 };
    const months = monthsBetween(monthKey(R[0].date), monthKey(R[R.length - 1].date));
    const x = k => m.l + (months.indexOf(k) / (months.length - 1)) * (W - m.l - m.r);
    const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img", "aria-label": "Recurring topics and how each vote went" }, host);
    const surface = getComputedStyle(document.body).getPropertyValue("--paper").trim() || "#fff";
    threads.forEach(([sub, rs], i) => {
      const cy = top + i * (rowH + (narrow ? 14 : 0)) + rowH / 2 + (narrow ? 6 : 0);
      const color = catColor(rs[0].category)[0];
      if (narrow) s("text", { x: 0, y: cy - 16, class: "lbl" }, svg).textContent = sub;
      else s("text", { x: labelW, y: cy + 4, "text-anchor": "end", class: "lbl" }, svg).textContent = sub;
      s("line", { x1: m.l, x2: W - m.r, y1: cy, y2: cy, class: "grid" }, svg);
      const xs = rs.map(r => x(monthKey(r.date)));
      s("line", { x1: xs[0], x2: xs[xs.length - 1], y1: cy, y2: cy, stroke: color, "stroke-width": 3, "stroke-linecap": "round" }, svg);
      let lastLabelX = -1e9;
      rs.forEach((r, j) => {
        const ok = passed(r), pend = pending(r);
        const dot = s("circle", { cx: xs[j], cy, r: 7, fill: ok ? color : surface, stroke: ok ? surface : color, "stroke-width": ok ? 2 : 3, opacity: pend ? 0.55 : 1 }, svg);
        if (j === 0 || xs[j] - lastLabelX >= 30) { s("text", { x: xs[j], y: cy + 20, "text-anchor": "middle" }, svg).textContent = "#" + r.number; lastLabelX = xs[j]; }
        const hit = s("circle", { cx: xs[j], cy, r: 14, class: "hit", tabindex: 0, role: "button", "aria-label": `${sub}: #${r.number}, ${r.result}` }, svg);
        const tally = pend ? "tally pending" : `${r.yes}–${r.no}–${r.abstain}`;
        const html = `<b>#${r.number} · ${esc(r.result)} · ${tally}</b>${esc(r.title)}<div style="margin-top:4px;color:var(--muted)">${monthLabel(monthKey(r.date))}</div>`;
        hit.addEventListener("pointerenter", e => { dot.setAttribute("r", 9); showTip(html, e.clientX, e.clientY); });
        hit.addEventListener("pointermove", e => showTip(html, e.clientX, e.clientY));
        hit.addEventListener("pointerleave", () => { dot.setAttribute("r", 7); hideTip(); });
        hit.addEventListener("click", () => openResolution(r.number));
        hit.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openResolution(r.number); } });
      });
    });
    const axisY = H - 6, every = narrow ? 4 : 2;
    months.forEach((k, i) => { if (i % every === 0 || i === months.length - 1) s("text", { x: x(k), y: axisY, "text-anchor": "middle" }, svg).textContent = monthLabel(k); });
  }

  // ---------- headline ----------
  function lede() {
    const done = R.filter(r => !pending(r));
    const split = r => Number(r.no) > 0 || Number(r.abstain) > 0;
    const y1 = done.filter(r => r.date < "2026-01-01"), y2 = done.filter(r => r.date >= "2026-01-01");
    const pct = (a, b) => b ? Math.round(a / b * 100) : 0;
    const counts = {}; R.forEach(r => counts[r.category] = (counts[r.category] || 0) + 1);
    const topCats = Object.entries(counts).sort((a, b) => b[1] - a[1]);
    const tied = topCats.filter(c => c[1] === topCats[0][1]).map(c => c[0]);
    document.getElementById("trend-lede").textContent =
      `In 2025, ${pct(y1.filter(split).length, y1.length)}% of votes had at least one "no" or abstention; in 2026 so far it's ${pct(y2.filter(split).length, y2.length)}%. ` +
      `The council's most frequent topics are ${tied.join(" and ")} (${topCats[0][1]} resolutions each).`;
  }

  function drawAll() {
    if (!R.length || document.getElementById("tab-trends").classList.contains("hidden")) return;
    drawTopics(); drawMargins(); drawThreads();
  }

  window.renderTrends = function (resolutions, cc) {
    R = resolutions.slice().sort((a, b) => a.date.localeCompare(b.date) || Number(a.number) - Number(b.number));
    catColor = cc; lede();
    document.querySelectorAll('#tab-trends .seg button').forEach(b => b.addEventListener("click", () => {
      mode = b.dataset.mode;
      document.querySelectorAll('#tab-trends .seg button').forEach(o => o.setAttribute("aria-pressed", String(o === b)));
      drawTopics();
    }));
    document.querySelector('nav.tabs button[data-tab="trends"]').addEventListener("click", () => requestAnimationFrame(drawAll));
    let t; window.addEventListener("resize", () => { clearTimeout(t); t = setTimeout(drawAll, 150); });
    window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", drawAll);
    if (location.hash === "#trends") document.querySelector('nav.tabs button[data-tab="trends"]').click();
  };
})();
