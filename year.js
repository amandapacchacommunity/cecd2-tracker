// School year tab: one column per month of the school year, one tile per resolution.
// Built from data/resolutions.csv, so a new row shows up here as soon as it's committed.
(function () {
  "use strict";
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const FULL = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  const SHORT = { "Academics & Programs": "Academics", "Equity & Inclusion": "Equity", "Health & Safety": "Health & Safety",
                  "Operations & Facilities": "Operations", "Governance & Admin": "Governance", "Admissions & Enrollment": "Admissions" };

  let R = [], catColor, meta = {}, year = null;
  const K = () => window.TrendsKit;

  // A school year runs July to June. July and August only show when the council voted then.
  const syOf = d => { const [y, m] = d.split("-").map(Number); return m >= 7 ? y : y - 1; };
  const syLabel = y => `${y}–${String(y + 1).slice(2)}`;
  const key = (y, m) => `${y}-${String(m).padStart(2, "0")}`;
  const todayKey = () => { const t = new Date(); return key(t.getFullYear(), t.getMonth() + 1); };

  function monthsOf(y) {
    const out = [];
    for (const m of [7, 8]) if (R.some(r => r.date.startsWith(key(y, m)))) out.push(key(y, m));
    for (let m = 9; m <= 12; m++) out.push(key(y, m));
    for (let m = 1; m <= 6; m++) out.push(key(y + 1, m));
    return out;
  }

  // "Tuesday, December 15, 2026 · 6:30 PM" -> { key: "2026-12", day: 15 }
  function nextMeeting() {
    const t = meta.next_meeting && meta.next_meeting.date;
    const m = t && t.match(/(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),\s+(\d{4})/);
    if (!m) return null;
    const mm = FULL.indexOf(m[1]) + 1, k = key(Number(m[3]), mm);
    return k >= todayKey() ? { key: k, label: `${MONTHS[mm - 1]} ${m[2]}` } : null;
  }

  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
  const state = r => K().pending(r) && K().passed(r) ? "pend" : K().passed(r) ? "pass" : K().pending(r) ? "wait" : "fail";
  const GLYPH = { pass: "✓", fail: "✕", pend: "✓", wait: "…" };
  const WORD = { pass: "Passed", fail: "Failed", pend: "Passed, tally pending", wait: "Pending" };

  function render() {
    const host = document.getElementById("year-grid");
    if (!host || !R.length) return;
    const months = monthsOf(year);
    const now = todayKey(), nm = nextMeeting();
    const inYear = R.filter(r => syOf(r.date) === year);
    host.replaceChildren();
    host.style.setProperty("--n", months.length);

    let running = 0;
    const totalPassed = inYear.filter(r => K().passed(r)).length;
    months.forEach((k, i) => {
      const [yy, mm] = k.split("-").map(Number);
      const rs = inYear.filter(r => r.date.startsWith(k));
      const np = rs.filter(r => K().passed(r)).length;
      running += np;
      const future = k > now;
      const col = el("li", "yr-month" + (future ? " future" : "") + (k === now ? " now" : ""));
      col.style.setProperty("--i", i);
      const head = el("div", "yr-head");
      head.append(el("b", null, MONTHS[mm - 1]));
      if (k === now) head.append(el("span", "yr-now", "Now"));
      col.append(head);

      const tiles = el("div", "yr-tiles");
      rs.forEach((r, j) => {
        const st = state(r);
        const b = el("button", "yr-tile " + st);
        b.type = "button";
        b.style.setProperty("--cat", catColor(r.category)[0]);
        b.style.setProperty("--d", j);
        b.setAttribute("aria-label", `#${r.number}: ${r.title}. ${SHORT[r.category] || r.category}. ${WORD[st]}${r.yes !== "" ? ", " + r.yes + " to " + r.no : ""}. Open resolution.`);
        b.append(el("span", "g", GLYPH[st]), el("span", "n", "#" + r.number));
        const html = K().detail(r, `<div class="t-k">${MONTHS[mm - 1]} ${yy}</div>${rs.length} resolution${rs.length > 1 ? "s" : ""} this month · ${running} passed so far in ${syLabel(year)}`);
        b.addEventListener("pointerenter", e => { if (e.pointerType === "mouse") K().showTip(html, e.clientX, e.clientY); });
        b.addEventListener("pointermove", e => { if (e.pointerType === "mouse") K().showTip(html, e.clientX, e.clientY); });
        b.addEventListener("pointerleave", e => { if (e.pointerType === "mouse") K().hideTip(); });
        b.addEventListener("focus", () => { const p = b.getBoundingClientRect(); K().showTip(html, p.right, p.top); });
        b.addEventListener("blur", () => K().hideTip());
        K().tapOpen(b, r.number, e => K().showTip(html, e.clientX, e.clientY));
        b.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); K().openResolution(r.number); } });
        tiles.append(b);
      });
      if (!rs.length) {
        const label = nm && nm.key === k ? `Meeting ${nm.label}` : future ? "Upcoming" : "No votes";
        tiles.append(el("span", "yr-empty" + (nm && nm.key === k ? " next" : ""), label));
      }
      col.append(tiles);

      const foot = el("div", "yr-foot");
      if (!future || rs.length) {
        foot.append(el("span", "yr-add", rs.length ? (np ? `+${np} passed` : "none passed") : ""));
        const bar = el("span", "yr-bar"); const fill = el("i");
        fill.style.width = totalPassed ? (running / totalPassed * 100) + "%" : "0";
        bar.append(fill);
        foot.append(bar, el("span", "yr-run", `${running} so far`));
      }
      col.append(foot);
      host.append(col);
    });

    // Headline in plain words
    const np = inYear.filter(r => state(r) === "pass").length, pend = inYear.filter(r => state(r) === "pend").length;
    const nf = inYear.filter(r => state(r) === "fail").length, wait = inYear.filter(r => state(r) === "wait").length;
    const last = inYear[inYear.length - 1];
    const parts = [`${np + pend} passed`, `${nf} failed`];
    if (pend) parts.push(`${pend} of the passed still waiting on a final tally`);
    if (wait) parts.push(`${wait} pending`);
    let sum = inYear.length
      ? `${syLabel(year)}${months[months.length - 1] < now ? " school year" : " so far"}: ${inYear.length} resolution${inYear.length > 1 ? "s" : ""} voted on, ${parts.join(", ")}. Most recent vote: ${K().fullDate(last.date)}.`
      : `${syLabel(year)}: no resolutions recorded yet.`;
    if (nm && syOf(nm.key + "-01") === year) sum += ` Next meeting: ${meta.next_meeting.date}.`;
    document.getElementById("year-summary").textContent = sum;

    // Accessible list version
    const rows = inYear.map(r => `<tr><td>${FULL[Number(r.date.slice(5, 7)) - 1]}</td><td class="n">#${r.number}</td><td>${K().esc(r.title)}</td><td>${K().esc(SHORT[r.category] || r.category)}</td><td>${WORD[state(r)]}${r.yes !== "" ? " " + r.yes + "–" + r.no : ""}</td></tr>`).join("");
    document.getElementById("year-table").innerHTML = inYear.length
      ? `<div class="tablewrap"><table><thead><tr><th>Month</th><th>#</th><th>Resolution</th><th>Topic</th><th>Result</th></tr></thead><tbody>${rows}</tbody></table></div>` : "";

    document.querySelectorAll("#year-pick button").forEach(b => b.setAttribute("aria-pressed", String(Number(b.dataset.year) === year)));
  }

  // Check for newly recorded resolutions every few minutes while the page is open.
  let baseline = null;
  function watch() {
    const check = () => fetch("data/resolutions.csv", { cache: "no-cache" }).then(r => r.text()).then(t => {
      if (baseline === null) { baseline = t; return; }
      if (t !== baseline) document.getElementById("year-fresh").hidden = false;
    }).catch(() => {});
    check();
    setInterval(() => { if (!document.hidden) check(); }, 5 * 60 * 1000);
    document.addEventListener("visibilitychange", () => { if (!document.hidden) check(); });
    document.getElementById("year-reload").addEventListener("click", () => location.reload());
  }

  window.renderYear = function (resolutions, cc, m) {
    R = resolutions.slice().sort((a, b) => a.date.localeCompare(b.date) || Number(a.number) - Number(b.number));
    catColor = cc; meta = m || {};
    const t = new Date(), current = (t.getMonth() + 1) >= 7 ? t.getFullYear() : t.getFullYear() - 1;
    const years = [...new Set(R.map(r => syOf(r.date)))];
    if (!years.includes(current) && current > Math.max(...years)) years.push(current);
    years.sort();
    const asked = new URLSearchParams(location.search).get("year");
    const askedY = asked && Number(asked.slice(0, 4));
    year = years.includes(askedY) ? askedY : years.includes(current) ? current : years[years.length - 1];

    const pick = document.getElementById("year-pick");
    years.forEach(y => {
      const b = el("button", null, syLabel(y)); b.type = "button"; b.dataset.year = y;
      b.addEventListener("click", () => { year = y; render(); });
      pick.append(b);
    });

    const legend = document.getElementById("year-topics");
    Object.keys(SHORT).forEach(c => {
      const sp = el("span"); const sw = el("i", "sw"); sw.style.setProperty("--cat", cc(c)[0]);
      sp.append(sw, SHORT[c]); legend.append(sp);
    });

    render();
    watch();
    if (location.hash === "#school-year") document.querySelector('nav.tabs button[data-tab="year"]').click();
  };
})();
