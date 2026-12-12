// School map tab: the District 2 schools the council represents, drawn as 3D columns on a tilted map.
// Column height = students enrolled. Shape and color give the school type.
// Data: data/schools.csv and data/map-shapes.json, both built from NYC Open Data by scripts/build-map-data.py.
(function () {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  // Each type has its own color AND its own column shape, so the type reads without color.
  const TYPES = [
    ["Elementary", "var(--m-elem)", "Elementary (K–5)", "round"],
    ["Middle", "var(--m-mid)", "Middle (6–8)", "square"],
    ["K-8", "var(--m-k8)", "K–8", "hexagon"],
    ["Grades 6-12", "var(--m-612)", "Grades 6–12", "diamond"]
  ];
  const SHAPE = Object.fromEntries(TYPES.map(t => [t[0], t[3]]));
  // Corners of each footprint, as angles in degrees around the center.
  const CORNERS = {
    round: Array.from({ length: 28 }, (_, i) => i * 360 / 28),
    square: [45, 135, 225, 315],
    hexagon: [0, 60, 120, 180, 240, 300],
    diamond: [0, 90, 180, 270]
  };
  // A prism seen from above and in front: visible side faces, then the lid.
  function prism(parent, shape, x, y, r, h, tilt) {
    const k = shape === "square" ? 1.25 : shape === "diamond" ? 1.3 : 1;
    const pts = CORNERS[shape].map(a => [x + Math.cos(a * Math.PI / 180) * r * k, y + Math.sin(a * Math.PI / 180) * r * k * tilt]);
    const n = pts.length;
    for (let i = 0; i < n; i++) {
      const p = pts[i], q = pts[(i + 1) % n];
      const mx = (p[0] + q[0]) / 2 - x, my = (p[1] + q[1]) / 2 - y;
      if (my <= 0.01) continue;                        // faces pointing away are hidden
      const light = Math.max(-0.35, Math.min(0.35, -mx / (r * k) * 0.35));
      const d = `M${p[0]} ${p[1]}L${q[0]} ${q[1]}L${q[0]} ${q[1] - h}L${p[0]} ${p[1] - h}Z`;
      s("path", { d, class: "m-side" }, parent);
      s("path", { d, fill: light > 0 ? "#fff" : "#000", "fill-opacity": Math.abs(light).toFixed(2), stroke: "none" }, parent);
    }
    s("path", { d: "M" + pts.map(p => `${p[0]} ${p[1] - h}`).join("L") + "Z", class: "m-top" }, parent);
  }
  function icon(shape, color) {
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 20 20"); svg.setAttribute("width", "16"); svg.setAttribute("height", "16");
    svg.setAttribute("aria-hidden", "true"); svg.style.setProperty("--c", color); svg.classList.add("m-icon");
    prism(svg, shape, 10, 15, 5, 9, 0.6);
    return svg;
  }
  const COLOR = Object.fromEntries(TYPES.map(t => [t[0], t[1]]));
  const LABEL = Object.fromEntries(TYPES.map(t => [t[0], t[2]]));
  let S = [], SHAPES = null, hidden = new Set();
  const K = () => window.TrendsKit;

  function s(tag, attrs, parent) {
    const n = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) n.setAttribute(k, v);
    if (parent) parent.append(n);
    return n;
  }

  // Lat/lon to flat meters, turned so Manhattan's street grid lines up with the screen, then tilted back.
  const LAT0 = 40.74, LON0 = -73.99, COS = Math.cos(LAT0 * Math.PI / 180), TILT = 0.6;
  function projector(vertical) {
    // Manhattan's avenues run about 29 degrees east of true north.
    const a = (vertical ? 29 : 29 - 90 + 24) * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
    return ([lon, lat]) => {
      const x = (lon - LON0) * COS * 111320, y = (lat - LAT0) * 110540;
      const rx = x * ca - y * sa, ry = x * sa + y * ca;
      return [rx, -ry * TILT];
    };
  }

  function draw() {
    const host = document.getElementById("map3d");
    if (!host || !SHAPES || host.offsetParent === null) return;
    host.replaceChildren();
    const W = host.clientWidth || 800, vertical = W < 600;
    const P = projector(vertical);
    // Fit the district (not all of Manhattan) to the box.
    const pts = SHAPES.district.flat().map(P);
    const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]);
    const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
    const pad = { l: 24, r: 24, t: vertical ? 90 : 110, b: 30 };
    const k = (W - pad.l - pad.r) / (maxX - minX);
    const H = Math.round((maxY - minY) * k + pad.t + pad.b);
    const tx = p => { const q = P(p); return [pad.l + (q[0] - minX) * k, pad.t + (q[1] - minY) * k]; };
    const ring = r => "M" + r.map(p => tx(p).map(v => v.toFixed(1)).join(" ")).join("L") + "Z";

    const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img",
      "aria-label": `Map of ${S.length} District 2 schools. Use the list below the map for the same information.` }, host);
    const defs = s("defs", {}, svg);
    defs.innerHTML = `<clipPath id="mapclip"><rect x="0" y="0" width="${W}" height="${H}" rx="12"/></clipPath>
`;
    const g0 = s("g", { "clip-path": "url(#mapclip)" }, svg);
    s("rect", { x: 0, y: 0, width: W, height: H, class: "m-water" }, g0);
    // Land: all of Manhattan, then the district raised on top as a thick slab.
    SHAPES.manhattan.forEach(r => s("path", { d: ring(r), class: "m-land" }, g0));
    const slab = s("g", { transform: "translate(0 6)" }, g0);
    SHAPES.district.forEach(r => s("path", { d: ring(r), class: "m-edge" }, slab));
    SHAPES.district.forEach(r => s("path", { d: ring(r), class: "m-district" }, g0));

    // Columns, back to front. Schools that share a building sit side by side.
    const byBldg = {};
    S.forEach(sc => (byBldg[sc.building] = byBldg[sc.building] || []).push(sc));
    const cols = S.map(sc => {
      const mates = byBldg[sc.building], i = mates.indexOf(sc);
      const [x, y] = tx([sc.lon, sc.lat]);
      return { sc, x: x + (i - (mates.length - 1) / 2) * 20, y };
    }).sort((a, b) => a.y - b.y || a.x - b.x);
    const rx = vertical ? 6 : 8, maxH = vertical ? 70 : 95;
    const most = Math.max(...S.map(sc => Number(sc.enrollment) || 0));
    const tops = {};
    cols.forEach(({ sc, x, y }, n) => {
      const h = Math.max(6, (Number(sc.enrollment) || 0) / most * maxH);
      (tops[sc.neighborhood] = tops[sc.neighborhood] || []).push([x, y - h - rx * TILT * 1.4]);
      const g = s("g", { class: "m-col" + (hidden.has(sc.type) ? " off" : ""), tabindex: 0, role: "button",
        "aria-label": `${sc.name}. ${LABEL[sc.type]}, grades ${sc.grades}, ${sc.enrollment} students. ${sc.neighborhood}, ${sc.address}.` }, g0);
      g.style.setProperty("--c", COLOR[sc.type]); g.style.setProperty("--n", n);
      const body = s("g", { class: "m-body" }, g);
      prism(body, SHAPE[sc.type], x, y, rx, h, TILT);
      // Number tag at the foot, like a map pin
      const tag = sc.number.length > 2 ? 12 : 10;
      s("ellipse", { cx: x, cy: y + 4, rx: tag, ry: 7.5, class: "m-tag" }, g);
      const t = s("text", { x, y: y + 7.5, class: "m-num", "text-anchor": "middle" }, g);
      t.textContent = sc.number;
      const mates = byBldg[sc.building].filter(o => o !== sc);
      const html = () => `<div class="t-k">${LABEL[sc.type]} · grades ${K().esc(sc.grades)}</div><div class="t-title">${K().esc(sc.name)}</div>` +
        `<div class="t-meta">${K().esc(sc.neighborhood)} · ${K().esc(sc.address)} · ${K().esc(sc.dbn)}</div>` +
        (mates.length ? `<div class="t-sec t-meta">Shares a building with ${mates.map(m => K().esc(m.name)).join(" and ")}</div>` : "") +
        `<div class="t-sec"><b style="display:inline">${Number(sc.enrollment).toLocaleString("en-US")} students</b> <span class="t-meta">enrolled in ${K().esc(SHAPES.sources.enrollment.replace(/.*, /, ""))}</span></div>`;
      g.addEventListener("pointerenter", e => { if (e.pointerType === "mouse") K().showTip(html(), e.clientX, e.clientY); });
      g.addEventListener("pointermove", e => { if (e.pointerType === "mouse") K().showTip(html(), e.clientX, e.clientY); });
      g.addEventListener("pointerleave", e => { if (e.pointerType === "mouse") K().hideTip(); });
      g.addEventListener("pointerup", e => { if (e.pointerType !== "mouse") K().showTip(html(), e.clientX, e.clientY); });
      g.addEventListener("focus", () => { const r = g.getBoundingClientRect(); K().showTip(html(), r.right, r.top); });
      g.addEventListener("blur", () => K().hideTip());
    });

    // Neighborhood names float just above each neighborhood's columns, nudged up when two would touch.
    const placed = [];
    Object.entries(tops).sort((a, b) => Math.min(...b[1].map(p => p[1])) - Math.min(...a[1].map(p => p[1]))).forEach(([name, ps]) => {
      const w = name.length * (vertical ? 5.6 : 6.4) + 8;
      const x = Math.max(w / 2 + 4, Math.min(W - w / 2 - 4, ps.reduce((a, p) => a + p[0], 0) / ps.length));
      let y = Math.min(...ps.map(p => p[1])) - 4;
      for (let tries = 0; tries < 12 && placed.some(b => Math.abs(b.x - x) < (b.w + w) / 2 && Math.abs(b.y - y) < 12); tries++) y -= 12;
      placed.push({ x, y, w });
      const t = s("text", { x, y, class: "m-hood", "text-anchor": "middle" }, g0);
      t.textContent = name;
    });

    // Water and island names
    const hint = (lbl, p, anchor) => { const [x, y] = tx(p); const t = s("text", { x, y, class: "m-place", "text-anchor": anchor || "middle" }, g0); t.textContent = lbl; };
    hint("Governors Island", [-74.0165, 40.6862]);
    hint("Hudson River", [-74.025, 40.735]);
    hint("East River", [-73.9665, 40.7255]);
  }

  function renderList() {
    const rows = S.filter(sc => !hidden.has(sc.type)).slice().sort((a, b) => a.neighborhood.localeCompare(b.neighborhood) || Number(a.number) - Number(b.number)).map(sc =>
      `<tr><td class="n">${K().esc(sc.number)}</td><td>${K().esc(sc.name)}</td><td>${LABEL[sc.type]}</td><td>${K().esc(sc.grades)}</td><td>${K().esc(sc.neighborhood)}</td><td class="n">${Number(sc.enrollment).toLocaleString("en-US")}</td><td>${K().esc(sc.address)}</td></tr>`).join("");
    document.getElementById("map-table").innerHTML =
      `<div class="tablewrap"><table><thead><tr><th>#</th><th>School</th><th>Type</th><th>Grades</th><th>Neighborhood</th><th>Students</th><th>Address</th></tr></thead><tbody>${rows}</tbody></table></div>`;
  }

  window.renderMap = function (schools, shapes) {
    S = schools; SHAPES = shapes;
    const counts = Object.fromEntries(TYPES.map(t => [t[0], S.filter(sc => sc.type === t[0]).length]));
    document.getElementById("map-count").textContent =
      `${S.length} public schools: ${counts.Elementary} elementary, ${counts.Middle} middle, ${counts["K-8"]} K–8 and ${counts["Grades 6-12"]} that run from grade 6 to 12.`;
    const chips = document.getElementById("map-filter");
    TYPES.forEach(([type, color, label]) => {
      const b = document.createElement("button");
      b.type = "button"; b.setAttribute("aria-pressed", "true");
      b.append(icon(SHAPE[type], color), `${label} (${counts[type]})`);
      b.addEventListener("click", () => {
        hidden.has(type) ? hidden.delete(type) : hidden.add(type);
        b.setAttribute("aria-pressed", String(!hidden.has(type)));
        draw(); renderList();
      });
      chips.append(b);
    });
    document.getElementById("map-source").textContent = `Sources: ${shapes.sources.schools}. Enrollment: ${shapes.sources.enrollment}, the newest year published. ${shapes.sources.outlines}. All from NYC Open Data.`;
    const total = S.reduce((a, sc) => a + (Number(sc.enrollment) || 0), 0);
    document.getElementById("map-count").textContent += ` About ${Math.round(total / 1000).toLocaleString("en-US")},000 students in all.`;
    renderList();
    document.querySelector('nav.tabs button[data-tab="map"]').addEventListener("click", () => requestAnimationFrame(draw));
    let t; window.addEventListener("resize", () => { clearTimeout(t); t = setTimeout(draw, 150); });
    if (location.hash === "#school-map") document.querySelector('nav.tabs button[data-tab="map"]').click();
  };
})();
