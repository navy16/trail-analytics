/* Planificateur de course trail — modèle personnalisé.
 *
 * Pour chaque tronçon de 100 m :
 *   vitesse = v_plat × C(0)/C(pente)            (coût énergétique de Minetti 2002)
 *   - montée raide (> 6 %) : plafonnée par la VAM de montée pure de l'athlète
 *   - descente : gain/perte de Minetti pondéré par le « facteur descente » de l'athlète
 *   × fatigue (t / t0)^-(b-1)                    (b = exposant de Riegel calibré sur l'historique)
 *   × chaleur × nuit × technicité × effort choisi
 * Pur JS sans dépendance (navigateur et Node).
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.Planner = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const STEP = 100; // m
  const T0_H = 1.5; // durée de référence de v_plat (sorties d'entraînement 1-2 h)
  const VAM_PURE_FACTOR = 1.8; // VAM en montée pure ≈ 1,8 × D+/h moyen d'une sortie vallonnée

  function minetti(g) {
    g = Math.max(-0.45, Math.min(0.45, g));
    return 155.4 * g ** 5 - 30.4 * g ** 4 - 43.3 * g ** 3 + 46.3 * g ** 2 + 19.5 * g + 3.6;
  }

  function hav(a, b) {
    const p = Math.PI / 180;
    const x = Math.sin(((b.lat - a.lat) * p) / 2) ** 2 +
      Math.cos(a.lat * p) * Math.cos(b.lat * p) * Math.sin(((b.lon - a.lon) * p) / 2) ** 2;
    return 12742000 * Math.asin(Math.sqrt(x));
  }

  function attr(tag, name) {
    const m = new RegExp(name + '="([^"]+)"').exec(tag);
    return m ? parseFloat(m[1]) : NaN;
  }

  function parseGPX(text) {
    const pts = [];
    const re = /<trkpt\b([^>]*)>([\s\S]*?)<\/trkpt>/g;
    let m;
    while ((m = re.exec(text))) {
      const ele = /<ele>\s*([^<\s]+)\s*<\/ele>/.exec(m[2]);
      pts.push({ lat: attr(m[1], "lat"), lon: attr(m[1], "lon"), ele: ele ? parseFloat(ele[1]) : 0 });
    }
    const wpts = [];
    const wre = /<wpt\b([^>]*)>([\s\S]*?)<\/wpt>/g;
    while ((m = wre.exec(text))) {
      const n = /<name>\s*(?:<!\[CDATA\[)?([\s\S]*?)(?:\]\]>)?\s*<\/name>/.exec(m[2]);
      wpts.push({ lat: attr(m[1], "lat"), lon: attr(m[1], "lon"), name: n ? n[1].trim() : "Point" });
    }
    const nm = /<trk>[\s\S]*?<name>\s*(?:<!\[CDATA\[)?([\s\S]*?)(?:\]\]>)?\s*<\/name>/.exec(text);
    return { points: pts.filter((p) => isFinite(p.lat) && isFinite(p.lon)), waypoints: wpts, name: nm ? nm[1].trim() : "" };
  }

  /** Rééchantillonne à pas fixe, lisse l'altitude et calcule les pentes. */
  function buildProfile(points, waypoints) {
    if (points.length < 2) throw new Error("Trace trop courte");
    const cum = [0];
    for (let i = 1; i < points.length; i++) cum.push(cum[i - 1] + hav(points[i - 1], points[i]));
    const total = cum[cum.length - 1];
    const n = Math.max(2, Math.round(total / STEP) + 1);
    const raw = [];
    let j = 0;
    for (let i = 0; i < n; i++) {
      const d = Math.min(total, i * STEP);
      while (j < cum.length - 2 && cum[j + 1] < d) j++;
      const span = cum[j + 1] - cum[j] || 1;
      const t = Math.min(1, Math.max(0, (d - cum[j]) / span));
      raw.push(points[j].ele + t * (points[j + 1].ele - points[j].ele));
    }
    const ele = raw.map((_, i) => {
      let s = 0, c = 0;
      for (let k = Math.max(0, i - 1); k <= Math.min(n - 1, i + 1); k++) { s += raw[k]; c++; }
      return s / c;
    });
    const dist = ele.map((_, i) => Math.min(total, i * STEP));
    const seg = []; // un tronçon entre i et i+1
    let up = 0, down = 0;
    for (let i = 0; i < n - 1; i++) {
      const dx = dist[i + 1] - dist[i] || STEP;
      const dz = ele[i + 1] - ele[i];
      seg.push({ dx, g: Math.max(-0.4, Math.min(0.4, dz / dx)), dz });
      if (dz > 0) up += dz; else down -= dz;
    }
    const wps = (waypoints || []).map((w) => {
      let best = 0, bd = Infinity;
      for (let i = 0; i < points.length; i++) {
        const d = hav(w, points[i]);
        if (d < bd) { bd = d; best = i; }
      }
      return { name: w.name, km: cum[best] / 1000 };
    }).filter((w) => w.km > 0.2);
    return { dist, ele, seg, totalKm: total / 1000, dplus: up, dminus: down, waypoints: wps };
  }

  function segmentSpeed(g, a, o, tHours, clockH) {
    const vFlat = (a.v_flat_kmh / 3.6) * o.effort;
    const ratio = minetti(0) / minetti(g);
    let v;
    if (g >= 0) {
      v = vFlat * ratio;
      if (g > 0.06) v = Math.min(v, (a.vam_mh * VAM_PURE_FACTOR * o.effort) / 3600 / g);
    } else {
      v = vFlat * (1 + (a.descent_factor || 1) * (ratio - 1));
      v *= o.technical;
    }
    if (g >= 0) v *= Math.sqrt(o.technical);
    v *= Math.pow(Math.max(tHours, T0_H) / T0_H, -(a.fatigue_b - 1));
    v *= Math.max(0.8, 1 - 0.01 * Math.max(0, o.tempC - 15));
    if (clockH != null) {
      const h = ((clockH % 24) + 24) % 24;
      if (h < o.sunrise || h >= o.sunset) v *= o.nightFactor;
    }
    return Math.max(1.2 / 3.6, Math.min(v, 22 / 3.6));
  }

  const DEFAULTS = { effort: 1, technical: 1, tempC: 15, nightFactor: 0.9, sunrise: 6.5, sunset: 21, startH: 6, stops: [] };

  function simulate(profile, athlete, opts) {
    const o = Object.assign({}, DEFAULTS, opts);
    const stops = o.stops.slice().sort((x, y) => x.km - y.km);
    const n = profile.seg.length;
    const cumT = [0];
    const classTime = { montee: 0, plat: 0, descente: 0 };
    let t = 0, stopped = 0, si = 0;
    const stopRes = [];
    for (let i = 0; i < n; i++) {
      const s = profile.seg[i];
      const clock = o.startH + t / 3600;
      const v = segmentSpeed(s.g, athlete, o, t / 3600, clock);
      const dt = s.dx / v;
      t += dt;
      classTime[s.g > 0.03 ? "montee" : s.g < -0.03 ? "descente" : "plat"] += dt;
      const kmNow = profile.dist[i + 1] / 1000;
      while (si < stops.length && stops[si].km <= kmNow) {
        stopRes.push({ stop: stops[si], arrival: t });
        const add = (stops[si].stopMin || 0) * 60;
        t += add; stopped += add; si++;
      }
      cumT.push(t);
    }
    return { total: t, moving: t - stopped, stopped, cumT, classTime, stops: stopRes, opts: o };
  }

  function timeAtKm(profile, res, km) {
    const m = km * 1000;
    let i = 0;
    while (i < profile.dist.length - 1 && profile.dist[i + 1] < m) i++;
    const span = profile.dist[i + 1] - profile.dist[i] || 1;
    return res.cumT[i] + ((m - profile.dist[i]) / span) * (res.cumT[i + 1] - res.cumT[i]);
  }

  /** Tableau par section entre points de passage (départ → ravitos → arrivée). */
  function legs(profile, res, athlete, nutrition) {
    const marks = [{ km: 0, name: "Départ", stopMin: 0 }]
      .concat(res.opts.stops.slice().sort((a, b) => a.km - b.km))
      .concat([{ km: profile.totalKm, name: "Arrivée", stopMin: 0 }]);
    const out = [];
    let stopAcc = 0, prevDep = 0;
    for (let i = 1; i < marks.length; i++) {
      const a = marks[i - 1], b = marks[i];
      const i0 = Math.round((a.km * 1000) / STEP), i1 = Math.min(profile.seg.length, Math.round((b.km * 1000) / STEP));
      let up = 0, dn = 0;
      for (let k = i0; k < i1; k++) { const dz = profile.seg[k].dz; if (dz > 0) up += dz; else dn -= dz; }
      const arrMoving = i === marks.length - 1 ? res.total : res.stops[i - 1] ? res.stops[i - 1].arrival : timeAtKm(profile, res, b.km);
      const dur = arrMoving - prevDep;
      const h = dur / 3600;
      out.push({
        from: a.name, to: b.name, km: b.km, legKm: b.km - a.km, dplus: up, dminus: dn,
        arrival: arrMoving, duration: dur, stopMin: b.stopMin || 0, cutoffH: b.cutoffH,
        clock: res.opts.startH * 3600 + arrMoving,
        pace: dur / 60 / Math.max(0.001, b.km - a.km),
        carbs: Math.round(h * nutrition.carbsPerH), fluid: Math.round(h * nutrition.fluidPerH),
        sodium: Math.round(h * nutrition.sodiumPerH),
      });
      prevDep = arrMoving + (b.stopMin || 0) * 60;
    }
    return out;
  }

  function scenarios(profile, athlete, opts) {
    return [
      { id: "optimiste", label: "Optimiste", effort: 1.06 },
      { id: "cible", label: "Cible", effort: 1 },
      { id: "prudent", label: "Prudent", effort: 0.92 },
    ].map((s) => Object.assign(s, { res: simulate(profile, athlete, Object.assign({}, opts, { effort: s.effort })) }));
  }

  /** Profil synthétique (bosses de 10 %) pour une course passée dont on ne connaît que distance et D+. */
  function syntheticProfile(km, dplus) {
    const g = 0.1, upLen = dplus / g, nb = Math.max(1, Math.round(upLen / 800));
    const upPer = upLen / nb, flatPer = Math.max(0, km * 1000 - 2 * upLen) / (2 * nb);
    const seg = [], dist = [0], ele = [0];
    let x = 0, z = 0;
    const push = (len, gr) => {
      for (let d = 0; d < len; d += STEP) { const dx = Math.min(STEP, len - d); seg.push({ dx, g: gr, dz: gr * dx }); x += dx; z += gr * dx; dist.push(x); ele.push(z); }
    };
    for (let i = 0; i < nb; i++) { push(flatPer, 0); push(upPer, g); push(flatPer, 0); push(upPer, -g); }
    return { seg, dist, ele, totalKm: x / 1000, dplus, dminus: dplus };
  }

  /** Rejoue tes courses passées avec le modèle et ajuste (allure plat de course, exposant de fatigue b)
   *  par moindres carrés sur ln(prédit/réel). L'allure plat d'entraînement surestime en général le rythme de course. */
  function calibrate(athlete, races) {
    const rs = races.filter((r) => r.distance_km + r.dplus_m / 100 >= 30);
    const profiles = rs.map((r) => syntheticProfile(r.distance_km, r.dplus_m));
    const run = (k, b) => rs.map((r, i) => Math.log(simulate(profiles[i], Object.assign({}, athlete, { v_flat_kmh: athlete.v_flat_kmh * k, fatigue_b: b }), { technical: 0.93 }).total / r.moving_seconds));
    if (rs.length < 4) return { k: 1, b: athlete.fatigue_b, v_flat_kmh: athlete.v_flat_kmh, n: rs.length, bias: null, mae: null, rows: [] };
    let best = { k: 1, b: athlete.fatigue_b, sse: Infinity };
    for (let k = 0.7; k <= 1.0501; k += 0.01) {
      for (let b = 1.02; b <= 1.2001; b += 0.005) {
        const sse = run(k, b).reduce((s, x) => s + x * x, 0);
        if (sse < best.sse) best = { k, b, sse };
      }
    }
    const e = run(best.k, best.b);
    return {
      k: best.k, b: Math.round(best.b * 1000) / 1000, v_flat_kmh: Math.round(athlete.v_flat_kmh * best.k * 100) / 100, n: rs.length,
      bias: Math.exp(e.reduce((s, x) => s + x, 0) / e.length) - 1,
      mae: e.reduce((s, x) => s + Math.abs(Math.exp(x) - 1), 0) / e.length,
      rows: rs.map((r, i) => ({ name: r.name, date: r.date, km: r.distance_km, dplus: r.dplus_m, actual: r.moving_seconds, predicted: r.moving_seconds * Math.exp(e[i]) })),
    };
  }

  /** Compare la course à l'historique de l'athlète. */
  function readiness(profile, athlete) {
    const ke = profile.totalKm + profile.dplus / 100;
    const items = [];
    const r1 = ke / athlete.longest_km_effort;
    items.push({
      label: "Distance-effort vs ta plus longue sortie", value: `${ke.toFixed(0)} vs ${athlete.longest_km_effort.toFixed(0)} km-effort`,
      level: r1 <= 1 ? "ok" : r1 <= 1.3 ? "warn" : "risk",
      text: r1 <= 1 ? "Tu as déjà couru plus long : format maîtrisé." : r1 <= 1.3 ? "Léger palier à franchir : prévois 2 sorties longues proches de la distance." : "Palier important : course inédite en durée, privilégie la prudence et la nutrition.",
    });
    const r2 = profile.dplus / Math.max(1, athlete.longest_dplus_m);
    items.push({
      label: "D+ vs ton plus gros D+", value: `${Math.round(profile.dplus)} vs ${athlete.longest_dplus_m} m`,
      level: r2 <= 1 ? "ok" : r2 <= 1.3 ? "warn" : "risk",
      text: r2 <= 1 ? "Dénivelé déjà rencontré." : "Prépare des blocs de montée/descente cumulant ce D+ (cuisses = limite sur la descente).",
    });
    const wk = ke / Math.max(1, athlete.max_weekly_km_effort_12m);
    items.push({
      label: "Course vs ta semaine max (12 mois)", value: `${(wk * 100).toFixed(0)} %`,
      level: wk <= 1.2 ? "ok" : wk <= 2 ? "warn" : "risk",
      text: wk <= 1.2 ? "Charge comparable à ta plus grosse semaine." : "Course nettement supérieure à ta plus grosse semaine : l'étalement de la fatigue sera déterminant.",
    });
    return items;
  }

  function fmtDur(s) {
    s = Math.round(s);
    const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60);
    return `${h}h${String(m).padStart(2, "0")}`;
  }
  function fmtClock(s) {
    const t = ((Math.round(s / 60) % 1440) + 1440) % 1440;
    const d = Math.floor(Math.round(s / 60) / 1440);
    return `${String(Math.floor(t / 60)).padStart(2, "0")}:${String(t % 60).padStart(2, "0")}${d > 0 ? ` (J+${d})` : ""}`;
  }

  return { calibrate, syntheticProfile, minetti, parseGPX, buildProfile, simulate, scenarios, legs, readiness, timeAtKm, fmtDur, fmtClock, DEFAULTS };
});
