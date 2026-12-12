// School year tab: a timeline of the school year with every resolution placed on the day it was voted on,
// a "today" marker, and a live countdown to the next council meeting.
// Built from data/resolutions.csv and data/meta.json, so new rows show up without touching this file.
(function () {
  "use strict";
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const FULL = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  const SHORT = { "Academics & Programs": "Academics", "Equity & Inclusion": "Equity", "Health & Safety": "Health & Safety",
                  "Operations & Facilities": "Operations", "Governance & Admin": "Governance", "Admissions & Enrollment": "Admissions" };

  let R = [], meta = {}, year = null;
  const K = () => window.TrendsKit;
  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };

  // A school year runs July to June. The timeline starts in September unless the council voted in July or August.
  const syOf = d => { const [y, m] = d.split("-").map(Number); return m >= 7 ? y : y - 1; };
  const syLabel = y => `${y}–${String(y + 1).slice(2)}`;
  const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const dayNum = s => { const [y, m, d] = s.split("-").map(Number); return Date.UTC(y, m - 1, d) / 86400000; };

  // ---------- next meeting ----------
  // A wall-clock time in New York, as a real moment, whatever the reader's own time zone.
  function nyTime(y, mo, d, h, mi) {
    const guess = Date.UTC(y, mo - 1, d, h, mi);
    const p = Object.fromEntries(new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", hourCycle: "h23",
      year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric" })
      .formatToParts(new Date(guess)).map(x => [x.type, x.value]));
    const shown = Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour % 24, +p.minute);
    return new Date(guess + (guess - shown));
  }
  // "Tuesday, December 15, 2026 · 6:30 PM" -> { when: Date, day: "2026-12-15", short: "Dec 15" }
  function meeting() {
    const t = meta.next_meeting && meta.next_meeting.date;
    const m = t && t.match(/(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),\s+(\d{4})/);
    if (!m) return null;
    const mo = FULL.indexOf(m[1]) + 1, d = Number(m[2]), y = Number(m[3]);
    const tm = t.match(/(\d{1,2}):(\d{2})\s*(AM|PM)/i);
    let h = 18, mi = 30;
    if (tm) { h = Number(tm[1]) % 12 + (tm[3].toUpperCase() === "PM" ? 12 : 0); mi = Number(tm[2]); }
    return { when: nyTime(y, mo, d, h, mi), day: `${y}-${String(mo).padStart(2, "0")}-${String(d).padStart(2, "0")}`, short: `${MONTHS[mo - 1]} ${d}` };
  }
  function countdown(mt) {
    if (!mt) return { big: "Date to come", small: "The next meeting date hasn't been posted yet." };
    const ms = mt.when - Date.now();
    if (ms < -3 * 3600000) return { big: "Date to come", small: "The last meeting has passed. The next date will be posted soon." };
    if (ms <= 0) return { big: "Happening now", small: "under way now", soon: true };
    const mins = Math.floor(ms / 60000), days = Math.floor(mins / 1440), hrs = Math.floor(mins % 1440 / 60), m = mins % 60;
    const pl = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;
    const big = days >= 1 ? `${pl(days, "day")}, ${pl(hrs, "hour")}` : hrs >= 1 ? `${pl(hrs, "hour")}, ${pl(m, "minute")}` : pl(Math.max(1, m), "minute");
    return { big, small: days >= 1 ? `in ${pl(days, "day")}` : `in ${big}`, soon: days < 1 };
  }

  // ---------- results ----------
  const state = r => K().pending(r) && K().passed(r) ? "pend" : K().passed(r) ? "pass" : K().pending(r) ? "wait" : "fail";
  const GLYPH = { pass: "✓", fail: "✕", pend: "✓", wait: "…" };
  const WORD = { pass: "Passed", fail: "Failed", pend: "Passed, tally pending", wait: "Pending" };

  // Hover with a mouse, focus with a keyboard, first tap on a phone: all show the same details.
  function hoverable(node, html, open) {
    node.addEventListener("pointerenter", e => { if (e.pointerType === "mouse") K().showTip(html(), e.clientX, e.clientY); });
    node.addEventListener("pointermove", e => { if (e.pointerType === "mouse") K().showTip(html(), e.clientX, e.clientY); });
    node.addEventListener("pointerleave", e => { if (e.pointerType === "mouse") K().hideTip(); });
    node.addEventListener("focus", () => { const p = node.getBoundingClientRect(); K().showTip(html(), p.right, p.bottom); });
    node.addEventListener("blur", () => K().hideTip());
    if (open) {
      K().tapOpen(node, open, e => K().showTip(html(), e.clientX, e.clientY));
      node.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); K().openResolution(open); } });
    } else {
      node.addEventListener("pointerup", e => { if (e.pointerType !== "mouse") K().showTip(html(), e.clientX, e.clientY); });
    }
  }

  // ---------- what each resolution says ----------
  // Plain-language summaries of each published resolution, from data/resolution-details.json.
  // Written from the council's own documents; member names and votes are left out on purpose.
  let DETAILS = {};
  const LISTED = "https://www.cecd2.net/passed-resolutions";
  const DRIVE = id => `https://drive.google.com/file/d/${encodeURIComponent(id)}/view`;
  function listTip(r) {
    const d = DETAILS[r.number], e = K().esc, st = state(r);
    let h = `<div class="t-meta">#${r.number} · ${K().fullDate(r.date)}</div><div class="t-title">${e(r.title)}</div>` +
      `<span class="t-pill ${K().passed(r) ? "t-pass" : "t-fail"}">${GLYPH[st]} ${WORD[st]}${r.yes !== "" ? " " + r.yes + "–" + r.no : ""}</span>`;
    if (d) {
      h += `<div class="t-sec"><div class="t-k">What it asks for</div>${e(d.summary)}</div>`;
      if (d.points && d.points.length) h += `<div class="t-sec"><div class="t-k">Key points</div><ul>${d.points.map(p => `<li>${e(p)}</li>`).join("")}</ul></div>`;
      h += `<div class="t-hint">Summarized from the council's published resolution${d.resp ? " · NYCPS has responded" : K().passed(r) ? " · NYCPS response pending" : ""}. Links to the full text are in the row.</div>`;
    } else if (!K().passed(r)) {
      h += `<div class="t-sec t-meta">The council only publishes resolutions that pass, so there's no document to summarize for this one.</div>`;
    } else {
      h += `<div class="t-sec t-meta">The text of this resolution isn't published yet, so there's no summary.</div>`;
    }
    return h;
  }

  function render() {
    const host = document.getElementById("timeline");
    if (!host || !R.length) return;
    const inYear = R.filter(r => syOf(r.date) === year);
    const early = inYear.some(r => ["07", "08"].includes(r.date.slice(5, 7)));
    const start = `${year}-${early ? "07" : "09"}-01`, end = `${year + 1}-07-01`;
    const span = dayNum(end) - dayNum(start);
    const pos = s => Math.max(0, Math.min(100, (dayNum(s) - dayNum(start)) / span * 100));
    const today = iso(new Date()), mt = meeting();
    host.replaceChildren();

    // Track, filled up to today
    const track = el("div", "tl-track");
    const done = el("i", "tl-done"); done.style.setProperty("--p", pos(today) + "%");
    track.append(done); host.append(track);

    // Months: label, with a hover summary of that month's votes
    for (let d = new Date(start + "T00:00"); iso(d) < end; d.setMonth(d.getMonth() + 1)) {
      const key = iso(d).slice(0, 7), mo = d.getMonth(), yr = d.getFullYear();
      const rs = inYear.filter(r => r.date.startsWith(key));
      const b = el("button", "tl-month" + (iso(d) > today ? " future" : ""), MONTHS[mo]);
      b.type = "button"; b.style.setProperty("--p", pos(iso(d)) + "%");
      b.setAttribute("aria-label", `${FULL[mo]}: ${rs.length ? rs.length + " resolutions, " + rs.filter(K().passed).length + " passed" : "no votes"}`);
      hoverable(b, () => {
        let h = `<b>${FULL[mo]} ${yr}</b>`;
        if (!rs.length) return h + `<div class="t-meta">${key > today.slice(0, 7) ? "Still ahead." : "No resolutions voted on."}</div>`;
        const np = rs.filter(K().passed).length;
        h += `<div class="t-meta">${rs.length} voted on · ${np} passed${rs.length - np ? " · " + (rs.length - np) + " failed" : ""}</div><ul>`;
        h += rs.map(r => `<li><b style="display:inline">#${r.number}</b> ${K().esc(r.title.length > 60 ? r.title.slice(0, 58) + "…" : r.title)} <span class="t-pill ${K().passed(r) ? "t-pass" : "t-fail"}">${WORD[state(r)]}</span></li>`).join("");
        return h + "</ul>";
      });
      host.append(b);
    }

    // Meetings: one stack of resolutions per voting date
    const dates = [...new Set(inYear.map(r => r.date))];
    let running = 0;
    dates.forEach((day, gi) => {
      const rs = inYear.filter(r => r.date === day);
      running += rs.filter(K().passed).length;
      const soFar = running;
      const g = el("div", "tl-meet"); g.style.setProperty("--p", pos(day) + "%"); g.style.setProperty("--i", gi);
      const [, m, d] = day.split("-").map(Number);
      const stack = el("div", "tl-stack");
      rs.forEach((r, j) => {
        const st = state(r);
        const b = el("button", "tl-res " + st); b.type = "button"; b.style.setProperty("--d", j);
        b.setAttribute("aria-label", `#${r.number}: ${r.title}. ${SHORT[r.category] || r.category}. ${WORD[st]}${r.yes !== "" ? ", " + r.yes + " to " + r.no : ""}. Open resolution.`);
        b.append(el("span", "g", GLYPH[st]), el("span", "n", "#" + r.number));
        hoverable(b, () => K().detail(r, `<div class="t-k">${K().fullDate(day)} meeting</div>${soFar} passed so far in ${syLabel(year)}`), r.number);
        stack.append(b);
      });
      g.append(stack, el("span", "tl-date", `${MONTHS[m - 1]} ${d}`));
      host.append(g);
    });

    // Today
    if (today >= start && today < end) {
      const t = el("div", "tl-today"); t.style.setProperty("--p", pos(today) + "%");
      t.append(el("span", null, "Today"));
      host.append(t);
    }

    // Next meeting pin, with the countdown
    if (mt && mt.day >= start && mt.day < end && mt.when - Date.now() > -3 * 3600000) {
      const pin = el("button", "tl-pin" + (pos(mt.day) > 70 ? " flip" : "")); pin.type = "button"; pin.style.setProperty("--p", pos(mt.day) + "%");
      const c = countdown(mt);
      pin.append(el("b", null, `Next meeting · ${mt.short}`), el("span", "tl-pin-cd", c.small));
      pin.setAttribute("aria-label", `Next meeting ${meta.next_meeting.date}, ${c.small}. ${meta.next_meeting.place}.`);
      hoverable(pin, () => {
        const n = meta.next_meeting, cc = countdown(mt);
        return `<div class="t-k">Next meeting</div><div class="t-title">${K().esc(n.label)}</div><div>${K().esc(n.date)}</div>` +
          `<div class="t-meta">${K().esc(n.place)}</div><div class="t-sec"><b style="display:inline">${cc.big}</b> to go</div>` +
          (n.note ? `<div class="t-sec t-meta">${K().esc(n.note)}</div>` : "") + `<div class="t-hint">Zoom and speaker sign-up links are in the countdown above.</div>`;
      });
      host.append(pin);
    }

    // Plain-language summary
    const np = inYear.filter(r => state(r) === "pass").length, pend = inYear.filter(r => state(r) === "pend").length;
    const nf = inYear.filter(r => state(r) === "fail").length;
    const parts = [`${np + pend} passed`, `${nf} failed`];
    if (pend) parts.push(`${pend} of the passed still waiting on a final tally`);
    document.getElementById("year-summary").textContent = inYear.length
      ? `${syLabel(year)}${end <= today ? " school year" : " so far"}: ${inYear.length} resolution${inYear.length > 1 ? "s" : ""} voted on, ${parts.join(", ")}.`
      : `${syLabel(year)}: no resolutions recorded yet.`;

    // List version. Each row shows the resolution's details on hover, keyboard focus or tap,
    // and links to where the council publishes it.
    const rows = inYear.map(r => {
      const d = DETAILS[r.number];
      const links = d && d.doc
        ? `<a href="${DRIVE(d.doc)}" target="_blank" rel="noopener">Resolution</a>` +
          (d.resp ? ` · <a href="${DRIVE(d.resp)}" target="_blank" rel="noopener">NYCPS response</a>` : "") +
          ` · <a href="${LISTED}" target="_blank" rel="noopener">cecd2.net</a>`
        : `<span class="muted">Not posted</span>`;
      return `<tr tabindex="0" data-n="${r.number}"><td>${K().fullDate(r.date)}</td><td class="n">#${r.number}</td><td>${K().esc(r.title)}</td><td>${K().esc(SHORT[r.category] || r.category)}</td><td>${WORD[state(r)]}${r.yes !== "" ? " " + r.yes + "–" + r.no : ""}</td><td class="links">${links}</td></tr>`;
    }).join("");
    const table = document.getElementById("year-table");
    table.innerHTML = inYear.length
      ? `<p class="muted list-hint">Hover over a row, or tab to it, to see what the resolution asks for. On a phone, tap a row.</p><div class="tablewrap"><table class="year-list"><thead><tr><th>Date</th><th>#</th><th>Resolution</th><th>Topic</th><th>Result</th><th>Read it</th></tr></thead><tbody>${rows}</tbody></table></div>` : "";
    table.querySelectorAll("tr[data-n]").forEach(tr => {
      const r = inYear.find(x => x.number === tr.dataset.n);
      tr.setAttribute("aria-label", `#${r.number}: ${r.title}. ${WORD[state(r)]}.`);
      tr.setAttribute("aria-describedby", "tip");
      hoverable(tr, () => listTip(r));
    });
    document.querySelectorAll("#year-pick button").forEach(b => b.setAttribute("aria-pressed", String(Number(b.dataset.year) === year)));
  }

  // Countdown in the banner, refreshed every 30 seconds.
  function tick() {
    const box = document.getElementById("countdown");
    if (!box) return;
    const c = countdown(meeting());
    box.querySelector("b").textContent = c.big;
    box.querySelector("small").textContent = c.big === "Date to come" ? c.small : c.big === "Happening now" ? "The meeting is under way." : "until the next council meeting";
    box.classList.toggle("soon", !!c.soon);
    const cd = document.querySelector(".tl-pin-cd");
    if (cd) cd.textContent = c.small;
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
    document.addEventListener("visibilitychange", () => { if (!document.hidden) { check(); tick(); } });
    document.getElementById("year-reload").addEventListener("click", () => location.reload());
  }

  window.renderYear = function (resolutions, cc, m) {
    R = resolutions.slice().sort((a, b) => a.date.localeCompare(b.date) || Number(a.number) - Number(b.number));
    meta = m || {};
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

    render(); tick(); watch();
    // Details load on their own, so the page still works if this file is missing.
    fetch("data/resolution-details.json", { cache: "no-cache" }).then(r => r.ok ? r.json() : {})
      .then(j => { DETAILS = j || {}; render(); }).catch(() => {});
    setInterval(tick, 30000);
    if (location.hash === "#school-year") document.getElementById("school-year").scrollIntoView();
  };
})();
