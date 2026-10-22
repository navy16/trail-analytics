/* Mini-bibliothèque de graphiques SVG (sans dépendance), avec info-bulles au survol. */
const Charts = (() => {
  const NS = "http://www.w3.org/2000/svg";
  const tip = () => document.getElementById("tip");
  const showTip = (e, html) => {
    const t = tip(); t.innerHTML = html; t.hidden = false;
    const x = Math.min(e.clientX + 14, innerWidth - t.offsetWidth - 8);
    t.style.left = x + "px"; t.style.top = Math.max(8, e.clientY - t.offsetHeight - 10) + "px";
  };
  const hideTip = () => (tip().hidden = true);

  const nice = (max, n = 4) => {
    const raw = max / n, p = Math.pow(10, Math.floor(Math.log10(raw || 1))), m = raw / p;
    const step = (m <= 1 ? 1 : m <= 2 ? 2 : m <= 5 ? 5 : 10) * p;
    return { step, top: Math.ceil(max / step) * step || step };
  };
  const el = (tag, attrs = {}, parent) => {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  };
  const make = (host, W, H, label) => {
    host.innerHTML = "";
    const s = el("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart", role: "img", "aria-label": label });
    host.appendChild(s);
    return s;
  };
  const M = { l: 44, r: 12, t: 10, b: 26 };

  function yGrid(s, W, H, top, step, fmt) {
    const g = el("g", { class: "grid" }, s);
    for (let v = 0; v <= top + 1e-9; v += step) {
      const y = H - M.b - (v / top) * (H - M.t - M.b);
      el("line", { x1: M.l, x2: W - M.r, y1: y, y2: y }, g);
      const t = el("text", { x: M.l - 6, y: y + 4, "text-anchor": "end" }, s); t.textContent = fmt ? fmt(v) : v;
    }
  }

  function bars(host, { data, color = "var(--s1)", fmt = (v) => v, tipFn, label = "" }) {
    const W = 640, H = 220, s = make(host, W, H, label);
    const max = Math.max(1, ...data.map((d) => d.y)), { step, top } = nice(max);
    yGrid(s, W, H, top, step, fmt);
    const bw = (W - M.l - M.r) / data.length;
    data.forEach((d, i) => {
      const h = (d.y / top) * (H - M.t - M.b), x = M.l + i * bw + bw * 0.12, w = Math.max(1, bw * 0.76);
      const r = el("rect", { x, y: H - M.b - h, width: w, height: Math.max(0, h), rx: Math.min(4, w / 2), fill: color }, s);
      const hit = el("rect", { x: M.l + i * bw, y: M.t, width: bw, height: H - M.t - M.b, fill: "transparent" }, s);
      hit.addEventListener("mousemove", (e) => { r.setAttribute("opacity", 0.75); showTip(e, tipFn(d)); });
      hit.addEventListener("mouseleave", () => { r.removeAttribute("opacity"); hideTip(); });
      if (i % Math.ceil(data.length / 8) === 0) { const t = el("text", { x: x, y: H - 8 }, s); t.textContent = d.x; }
    });
  }

  function lines(host, { series, fmt = (v) => Math.round(v), tipFn, label = "", zero = false, area = false }) {
    const W = 640, H = 220, s = make(host, W, H, label);
    const all = series.flatMap((q) => q.pts);
    const xs = all.map((p) => p.x), x0 = Math.min(...xs), x1 = Math.max(...xs);
    const ymin = zero ? Math.min(0, ...all.map((p) => p.y)) : 0, ymax = Math.max(1, ...all.map((p) => p.y));
    const { step, top } = nice(ymax - Math.min(0, ymin));
    const lo = ymin < 0 ? -Math.ceil(-ymin / step) * step : 0, span = top - lo || 1;
    const X = (x) => M.l + ((x - x0) / (x1 - x0 || 1)) * (W - M.l - M.r), Y = (y) => H - M.b - ((y - lo) / span) * (H - M.t - M.b);
    const g = el("g", { class: "grid" }, s);
    for (let v = lo; v <= top + 1e-9; v += step) {
      el("line", { x1: M.l, x2: W - M.r, y1: Y(v), y2: Y(v) }, g);
      const t = el("text", { x: M.l - 6, y: Y(v) + 4, "text-anchor": "end" }, s); t.textContent = fmt(v);
    }
    if (zero) el("line", { x1: M.l, x2: W - M.r, y1: Y(0), y2: Y(0), class: "axis", stroke: "var(--muted)" }, s);
    const nt = 6;
    for (let i = 0; i <= nt; i++) {
      const x = x0 + ((x1 - x0) * i) / nt, d = new Date(x);
      const t = el("text", { x: X(x), y: H - 8, "text-anchor": i === 0 ? "start" : i === nt ? "end" : "middle" }, s);
      t.textContent = d.toLocaleDateString("fr-FR", { month: "short", year: "2-digit" });
    }
    series.forEach((q) => {
      const d = q.pts.map((p, i) => `${i ? "L" : "M"}${X(p.x).toFixed(1)},${Y(p.y).toFixed(1)}`).join("");
      if (area) el("path", { d: d + `L${X(q.pts.at(-1).x)},${Y(0)}L${X(q.pts[0].x)},${Y(0)}Z`, fill: q.color, opacity: 0.12 }, s);
      el("path", { d, fill: "none", stroke: q.color, "stroke-width": 2, "stroke-linejoin": "round", "stroke-dasharray": q.dash || "" }, s);
    });
    const cross = el("line", { y1: M.t, y2: H - M.b, stroke: "var(--muted)", "stroke-dasharray": "3 3", visibility: "hidden" }, s);
    const hit = el("rect", { x: M.l, y: M.t, width: W - M.l - M.r, height: H - M.t - M.b, fill: "transparent" }, s);
    hit.addEventListener("mousemove", (e) => {
      const r = s.getBoundingClientRect(), px = ((e.clientX - r.left) / r.width) * W;
      const x = x0 + ((px - M.l) / (W - M.l - M.r)) * (x1 - x0);
      const ref = series[0].pts; let bi = 0;
      for (let i = 1; i < ref.length; i++) if (Math.abs(ref[i].x - x) < Math.abs(ref[bi].x - x)) bi = i;
      cross.setAttribute("x1", X(ref[bi].x)); cross.setAttribute("x2", X(ref[bi].x)); cross.setAttribute("visibility", "visible");
      showTip(e, tipFn(bi, ref[bi].x));
    });
    hit.addEventListener("mouseleave", () => { cross.setAttribute("visibility", "hidden"); hideTip(); });
  }

  function radar(host, { dims, label = "" }) {
    const W = 440, H = 320, cx = W / 2, cy = H / 2 + 4, R = 112, s = make(host, W, H, label), n = dims.length;
    const P = (i, v) => { const a = (Math.PI * 2 * i) / n - Math.PI / 2; return [cx + Math.cos(a) * R * v, cy + Math.sin(a) * R * v]; };
    [0.25, 0.5, 0.75, 1].forEach((k) => el("polygon", { points: dims.map((_, i) => P(i, k).join(",")).join(" "), fill: "none", stroke: "var(--grid)" }, s));
    dims.forEach((d, i) => {
      const [x, y] = P(i, 1); el("line", { x1: cx, y1: cy, x2: x, y2: y, stroke: "var(--grid)" }, s);
      const [lx, ly] = P(i, 1.2); const t = el("text", { x: lx, y: ly + 4, "text-anchor": Math.abs(lx - cx) < 8 ? "middle" : lx < cx ? "end" : "start" }, s); t.textContent = d.label;
    });
    const poly = (key, stroke, fill, dash) => el("polygon", { points: dims.map((d, i) => P(i, (d[key] ?? 0) / 100).join(",")).join(" "), fill, stroke, "stroke-width": 2, "stroke-dasharray": dash || "" }, s);
    poly("previous_score", "var(--muted)", "none", "4 3");
    poly("score", "var(--s1)", "color-mix(in srgb, var(--s1) 22%, transparent)");
    dims.forEach((d, i) => {
      if (d.score == null) return;
      const [x, y] = P(i, d.score / 100);
      const c = el("circle", { cx: x, cy: y, r: 4.5, fill: "var(--s1)", stroke: "var(--surface)", "stroke-width": 2 }, s);
      c.addEventListener("mousemove", (e) => showTip(e, `<b>${d.label}</b> ${d.score.toFixed(0)}/100${d.previous_score != null ? `<br>an dernier : ${d.previous_score.toFixed(0)}` : ""}`));
      c.addEventListener("mouseleave", hideTip);
    });
  }

  function scatter(host, { series, xlabel, ylabel, tipFn, label = "" }) {
    const W = 640, H = 260, s = make(host, W, H, label);
    const pts = series.flatMap((q) => q.pts);
    const xmax = nice(Math.max(...pts.map((p) => p.x)), 5), ymin = Math.floor(Math.min(...pts.map((p) => p.y))), ymax = nice(Math.max(...pts.map((p) => p.y)), 4);
    const X = (x) => M.l + (x / xmax.top) * (W - M.l - M.r), Y = (y) => H - M.b - ((y - ymin) / (ymax.top - ymin || 1)) * (H - M.t - M.b);
    const g = el("g", { class: "grid" }, s);
    for (let v = ymin; v <= ymax.top; v += ymax.step) { el("line", { x1: M.l, x2: W - M.r, y1: Y(v), y2: Y(v) }, g); const t = el("text", { x: M.l - 6, y: Y(v) + 4, "text-anchor": "end" }, s); t.textContent = v; }
    for (let v = 0; v <= xmax.top; v += xmax.step) { const t = el("text", { x: X(v), y: H - 8, "text-anchor": "middle" }, s); t.textContent = v; }
    const t1 = el("text", { x: W - M.r, y: H - 8, "text-anchor": "end" }, s); t1.textContent = xlabel + " →";
    const t2 = el("text", { x: M.l + 4, y: M.t + 8 }, s); t2.textContent = "↑ " + ylabel;
    series.forEach((q) => q.pts.forEach((p) => {
      const c = el("circle", { cx: X(p.x), cy: Y(p.y), r: q.r || 3.5, fill: q.color, "fill-opacity": 0.75, stroke: "var(--surface)", "stroke-width": 1.5 }, s);
      c.addEventListener("mousemove", (e) => showTip(e, tipFn(p))); c.addEventListener("mouseleave", hideTip);
    }));
  }

  /** Profil altimétrique + repères de passage. marks: [{km,label}] */
  function elevation(host, { profile, marks = [], label = "" }) {
    const W = 760, H = 240, s = make(host, W, H, label), n = profile.ele.length;
    const lo = Math.min(...profile.ele), hi = Math.max(...profile.ele), pad = (hi - lo) * 0.08 || 10;
    const X = (m) => M.l + (m / profile.dist[n - 1]) * (W - M.l - M.r), Y = (e) => H - M.b - ((e - lo + pad) / (hi - lo + 2 * pad)) * (H - M.t - M.b - 14);
    const { step } = nice(hi - lo, 4);
    const g = el("g", { class: "grid" }, s);
    for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) { el("line", { x1: M.l, x2: W - M.r, y1: Y(v), y2: Y(v) }, g); const t = el("text", { x: M.l - 6, y: Y(v) + 4, "text-anchor": "end" }, s); t.textContent = v + " m"; }
    const d = profile.ele.map((e, i) => `${i ? "L" : "M"}${X(profile.dist[i]).toFixed(1)},${Y(e).toFixed(1)}`).join("");
    el("path", { d: d + `L${X(profile.dist[n - 1])},${H - M.b}L${M.l},${H - M.b}Z`, fill: "var(--s1)", opacity: 0.18 }, s);
    el("path", { d, fill: "none", stroke: "var(--s1)", "stroke-width": 1.8 }, s);
    const kmStep = nice(profile.totalKm, 6).step;
    for (let k = 0; k <= profile.totalKm; k += kmStep) { const t = el("text", { x: X(k * 1000), y: H - 8, "text-anchor": "middle" }, s); t.textContent = k + " km"; }
    marks.forEach((m) => {
      const x = X(m.km * 1000);
      el("line", { x1: x, x2: x, y1: M.t + 12, y2: H - M.b, stroke: "var(--s2)", "stroke-dasharray": "3 3" }, s);
      el("circle", { cx: x, cy: M.t + 12, r: 4.5, fill: "var(--s2)", stroke: "var(--surface)", "stroke-width": 2 }, s);
      const t = el("text", { x, y: M.t + 6, "text-anchor": "middle" }, s); t.textContent = m.label;
    });
    const cross = el("line", { y1: M.t + 14, y2: H - M.b, stroke: "var(--muted)", visibility: "hidden" }, s);
    const hit = el("rect", { x: M.l, y: M.t, width: W - M.l - M.r, height: H - M.t - M.b, fill: "transparent" }, s);
    hit.addEventListener("mousemove", (e) => {
      const r = s.getBoundingClientRect(), px = ((e.clientX - r.left) / r.width) * W;
      const i = Math.max(0, Math.min(n - 1, Math.round(((px - M.l) / (W - M.l - M.r)) * (n - 1))));
      cross.setAttribute("x1", X(profile.dist[i])); cross.setAttribute("x2", X(profile.dist[i])); cross.setAttribute("visibility", "visible");
      const g = i < n - 1 ? profile.seg[i].g * 100 : 0;
      showTip(e, `km ${(profile.dist[i] / 1000).toFixed(1)} · ${Math.round(profile.ele[i])} m · pente ${g.toFixed(0)} %${marks._tip ? "<br>" + marks._tip(profile.dist[i] / 1000) : ""}`);
    });
    hit.addEventListener("mouseleave", () => { cross.setAttribute("visibility", "hidden"); hideTip(); });
  }

  return { bars, lines, radar, scatter, elevation, showTip, hideTip };
})();
