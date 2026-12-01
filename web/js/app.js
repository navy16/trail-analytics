(() => {
  const D = window.TRAIL_DATA, P = window.Planner;
  const $ = (s, r = document) => r.querySelector(s);
  const fmt = (v, d = 0) => (v == null ? "–" : Number(v).toLocaleString("fr-FR", { maximumFractionDigits: d, minimumFractionDigits: d }));
  const dur = (s) => P.fmtDur(s);
  const pace = (kmh) => { const m = 60 / kmh; return `${Math.floor(m)}:${String(Math.round((m % 1) * 60)).padStart(2, "0")}`; };
  const fdate = (s) => new Date(s).toLocaleDateString("fr-FR", { day: "2-digit", month: "short", year: "numeric" });
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  /* ---------- onglets & thème ---------- */
  const built = {};
  function show(tab) {
    document.querySelectorAll(".tab").forEach((s) => (s.hidden = s.id !== tab));
    document.querySelectorAll("#tabs button").forEach((b) => b.classList.toggle("on", b.dataset.tab === tab));
    if (!built[tab]) { built[tab] = true; ({ overview, profile, activities, planner, method })[tab](); }
    try { history.replaceState(null, "", "#" + tab); } catch (e) {}
  }
  $("#tabs").addEventListener("click", (e) => e.target.dataset.tab && show(e.target.dataset.tab));
  $("#theme").addEventListener("click", () => {
    const r = document.documentElement, dark = getComputedStyle(r).getPropertyValue("--bg").trim() === "#121211";
    r.dataset.theme = dark ? "light" : "dark";
    Object.keys(built).forEach((k) => { built[k] = false; }); show(location.hash.slice(1) || "overview");
  });

  /* ---------- Vue d'ensemble ---------- */
  function overview() {
    const k = D.kpis, root = $("#overview");
    const form = k.tsb > 5 ? ["Frais", "good"] : k.tsb > -10 ? ["Équilibré", "good"] : k.tsb > -25 ? ["Chargé", "warn"] : ["Très fatigué", "risk"];
    const stale = k.days_since_last > 10 ? `<p class="warn">⚠ Dernière activité il y a ${k.days_since_last} jours (${fdate(k.last_activity)}) : relance <code>extract_strava.py</code> puis <code>python -m trailboard build</code>.</p>` : "";
    root.innerHTML = `
      <h1>Vue d'ensemble</h1>
      <p class="sub">Données au ${fdate(D.generated_for)} — ${Object.entries(D.sources).map(([s, n]) => `${n} sorties ${s}`).join(", ")}.</p>${stale}
      <div class="grid kpis">
        ${kpi("Distance 12 mois", fmt(k.km_12m) + " km", `${k.sessions_12m} sorties · ${fmt(k.hours_12m)} h`)}
        ${kpi("D+ 12 mois", fmt(k.dplus_12m) + " m", "")}
        ${kpi("4 dernières semaines", fmt(k.km_4w) + " km", fmt(k.dplus_4w) + " m D+")}
        ${kpi("Fitness (CTL)", fmt(k.ctl, 1), "charge moyenne 42 j, km-effort/j")}
        ${kpi("Fatigue (ATL)", fmt(k.atl, 1), "charge moyenne 7 j")}
        ${kpi("Forme (TSB)", `<span class="${form[1]}">${k.tsb > 0 ? "+" : ""}${fmt(k.tsb, 1)}</span>`, form[0])}
      </div>
      <div class="grid two" style="margin-top:12px">
        <div class="card"><div class="row"><h2>Volume hebdomadaire</h2><span class="seg" id="wm"></span><span class="seg" id="wr"></span></div><div id="wk"></div></div>
        <div class="card"><h2>Fitness &amp; fatigue</h2><div class="legend"><span><i class="sw" style="background:var(--s1)"></i>Fitness (CTL)</span><span><i class="sw" style="background:var(--s2)"></i>Fatigue (ATL)</span></div><div id="pmc"></div>
          <h2 style="margin-top:8px">Forme (TSB = CTL − ATL)</h2><div id="tsb"></div></div>
      </div>
      <div class="card" style="margin-top:12px"><h2>Meilleures performances par distance-effort</h2>
        <p class="note">Vitesse équivalent-plat maximale sur des sorties de taille comparable (km-effort = km + D+/100).</p><div class="scroll"><table><thead><tr><th>Bande</th><th class="l">Sortie</th><th>Date</th><th>Distance</th><th>D+</th><th>Temps</th><th>Vitesse éq.</th></tr></thead><tbody>
        ${D.records.map((r) => `<tr><td>${r.band} km-e</td><td class="l name">${esc(r.name)}</td><td>${fdate(r.date)}</td><td>${r.distance_km} km</td><td>${r.dplus_m} m</td><td>${dur(r.duration_seconds)}</td><td>${r.eq_speed_kmh} km/h</td></tr>`).join("")}</tbody></table></div></div>`;

    const metrics = { km_effort: ["km-effort", 0], distance_km: ["km", 0], dplus_m: ["D+ (m)", 0], hours: ["heures", 1] };
    let m = "km_effort", range = 52;
    const draw = () => {
      const rows = D.weekly.slice(-range);
      Charts.bars($("#wk"), {
        label: "Volume par semaine", data: rows.map((w) => ({ x: new Date(w.week).toLocaleDateString("fr-FR", { month: "short", year: "2-digit" }), y: w[m], w })),
        fmt: (v) => fmt(v), tipFn: (d) => `Semaine du ${fdate(d.w.week)}<br><b>${fmt(d.y, 1)}</b> ${metrics[m][0]}<br>${d.w.sessions} sorties · ${fmt(d.w.distance_km)} km · ${fmt(d.w.dplus_m)} m D+`,
      });
    };
    seg($("#wm"), Object.entries(metrics).map(([id, v]) => [id, v[0]]), m, (v) => { m = v; draw(); });
    seg($("#wr"), [[26, "6 mois"], [52, "1 an"], [104, "2 ans"]], range, (v) => { range = +v; draw(); });
    draw();
    const L = D.load.map((r) => ({ ...r, x: new Date(r.d).getTime() }));
    Charts.lines($("#pmc"), { label: "CTL et ATL", series: [{ color: "var(--s1)", pts: L.map((r) => ({ x: r.x, y: r.ctl })) }, { color: "var(--s2)", pts: L.map((r) => ({ x: r.x, y: r.atl })) }], tipFn: (i) => `${fdate(L[i].d)}<br>Fitness ${fmt(L[i].ctl, 1)}<br>Fatigue ${fmt(L[i].atl, 1)}` });
    Charts.lines($("#tsb"), { label: "Forme", zero: true, area: true, series: [{ color: "var(--s3)", pts: L.map((r) => ({ x: r.x, y: r.tsb })) }], tipFn: (i) => `${fdate(L[i].d)}<br>Forme ${fmt(L[i].tsb, 1)}` });
  }
  const kpi = (l, v, n) => `<div class="card kpi"><div class="l">${l}</div><div class="v">${v}</div><div class="n">${n}</div></div>`;
  function seg(host, items, cur, on) {
    host.innerHTML = items.map(([id, l]) => `<button data-id="${id}" class="${String(id) === String(cur) ? "on" : ""}">${l}</button>`).join("");
    host.onclick = (e) => { const id = e.target.dataset.id; if (!id) return; host.querySelectorAll("button").forEach((b) => b.classList.toggle("on", b === e.target)); on(id); };
  }

  /* ---------- Profil ---------- */
  const ADVICE = {
    vitesse: "Ajoute 1 séance/semaine d'allure spécifique : 6×1000 m ou 3×10 min à allure seuil, sur terrain plat.",
    endurance: "Allonge progressivement ta sortie longue (+10 %/sem. max), avec une semaine d'allègement toutes les 3-4 semaines.",
    montee: "Travaille la VAM : 6-8×3 min en côte à 8-12 %, et des sorties vallonnées avec bâtons en marche rapide.",
    descente: "Renforce l'excentrique (escaliers, descentes progressives) et fais des descentes techniques à vitesse contrôlée 1×/sem.",
    resistance: "Enchaîne des sorties longues avec le dernier tiers à allure cible, et travaille l'alimentation (60-90 g glucides/h).",
    regularite: "Vise 3 sorties/semaine minimum, même courtes : la régularité pèse plus que le volume ponctuel.",
    volume: "Augmente le volume hebdo de 5-10 % par bloc, en conservant 80 % du temps en endurance fondamentale.",
  };
  function profile() {
    const pr = D.profile, byKey = Object.fromEntries(pr.dimensions.map((d) => [d.key, d]));
    $("#profile").innerHTML = `
      <h1>Profil de coureur</h1><p class="sub">7 dimensions notées de 0 à 100 sur tes 12 derniers mois, comparées à l'année précédente. Les repères de notation sont dans l'onglet Méthodologie.</p>
      <div class="grid two">
        <div class="card"><div class="legend"><span><i class="sw" style="background:var(--s1)"></i>12 derniers mois</span><span><i class="sw" style="background:var(--muted)"></i>année précédente</span></div><div id="rad"></div></div>
        <div class="card">
          <h2>Points forts</h2>${pr.strengths.map((k) => `<p class="insight"><b class="good">▲ ${byKey[k].label}</b> — ${esc(byKey[k].insight)}</p>`).join("")}
          <h2 style="margin-top:12px">Points faibles</h2>${pr.weaknesses.map((k) => `<p class="insight"><b class="risk">▼ ${byKey[k].label}</b> — ${esc(byKey[k].insight)}<br><span class="note">Piste : ${ADVICE[k]}</span></p>`).join("")}
        </div>
      </div>
      <div class="card" style="margin-top:12px"><h2>Détail par dimension</h2>
      ${pr.dimensions.map((d) => `<div class="dim"><b>${d.label}</b><div class="bar"><i style="width:${d.score ?? 0}%"></i>${d.previous_score != null ? `<b style="left:${d.previous_score}%" title="an dernier"></b>` : ""}</div><span>${d.score == null ? "–" : fmt(d.score)}</span></div>
      <p class="insight">${esc(d.insight)}${d.confidence === "faible" ? ' <span class="chip">confiance faible</span>' : ""}</p>`).join("")}
      <p class="note">Le trait gris marque le score de l'année précédente.</p></div>`;
    Charts.radar($("#rad"), { dims: pr.dimensions, label: "Radar des 7 dimensions" });
  }

  /* ---------- Activités ---------- */
  function activities() {
    const A = D.activities.slice().reverse();
    let q = "", year = "", races = false, sort = ["date", -1];
    $("#activities").innerHTML = `<h1>Activités</h1><p class="sub">Toutes les sorties course/trail (Strava + RunMotion Coach), ${A.length} au total.</p>
      <div class="card"><div class="row"><h2>Vitesse équivalent-plat vs pente</h2><span class="note">Plus la pente moyenne augmente, plus la vitesse brute chute ; la vitesse éq. compense avec le D+.</span></div>
      <div class="legend"><span><i class="sw" style="background:var(--s1)"></i>sorties</span><span><i class="sw" style="background:var(--s2)"></i>courses</span></div><div id="sc"></div></div>
      <div class="card" style="margin-top:12px"><div class="form" style="margin-bottom:8px"><label>Recherche<input id="q" placeholder="nom…"></label>
      <label>Année<select id="yr"><option value="">Toutes</option>${[...new Set(A.map((a) => a.date.slice(0, 4)))].map((y) => `<option>${y}</option>`).join("")}</select></label>
      <label>Type<select id="rc"><option value="">Toutes sorties</option><option value="1">Courses seulement</option></select></label></div>
      <div class="scroll"><table><thead><tr>${[["date", "Date"], ["name", "Nom"], ["source", "Source"], ["distance_km", "km"], ["elevation_gain_m", "D+"], ["duration_seconds", "Durée"], ["average_speed_kmh", "Allure"], ["km_effort", "km-effort"], ["eq_speed_kmh", "Vit. éq."], ["vam_mh", "m D+/h"]].map(([k, l]) => `<th data-k="${k}">${l}</th>`).join("")}</tr></thead><tbody id="tb"></tbody></table></div></div>`;
    Charts.scatter($("#sc"), {
      label: "Vitesse équivalent plat selon la pente", xlabel: "D+ par km (m)", ylabel: "vitesse éq. (km/h)",
      series: [false, true].map((r) => ({ color: r ? "var(--s2)" : "var(--s1)", r: r ? 5 : 3, pts: A.filter((a) => !!a.is_race === r && a.dplus_per_km < 150).map((a) => ({ x: a.dplus_per_km, y: a.eq_speed_kmh, a })) })),
      tipFn: (p) => `<b>${esc(p.a.name)}</b><br>${fdate(p.a.date)}<br>${p.a.distance_km} km · ${p.a.elevation_gain_m} m D+<br>${p.a.eq_speed_kmh} km/h éq.`,
    });
    const draw = () => {
      const rows = A.filter((a) => (!q || a.name.toLowerCase().includes(q)) && (!year || a.date.startsWith(year)) && (!races || a.is_race))
        .sort((a, b) => (a[sort[0]] > b[sort[0]] ? 1 : -1) * sort[1]);
      $("#tb").innerHTML = rows.slice(0, 300).map((a) => `<tr><td class="l">${fdate(a.date)}</td><td class="l name" title="${esc(a.name)}">${a.is_race ? "🏁 " : ""}${esc(a.name)}</td><td>${a.source}</td><td>${fmt(a.distance_km, 1)}</td><td>${fmt(a.elevation_gain_m)}</td><td>${dur(a.duration_seconds)}</td><td>${pace(a.average_speed_kmh)}/km</td><td>${fmt(a.km_effort, 1)}</td><td>${fmt(a.eq_speed_kmh, 1)}</td><td>${fmt(a.vam_mh)}</td></tr>`).join("");
    };
    $("#q").oninput = (e) => { q = e.target.value.toLowerCase(); draw(); };
    $("#yr").onchange = (e) => { year = e.target.value; draw(); };
    $("#rc").onchange = (e) => { races = !!e.target.value; draw(); };
    $("#activities thead").onclick = (e) => { const k = e.target.dataset.k; if (k) { sort = [k, sort[0] === k ? -sort[1] : -1]; draw(); } };
    draw();
  }

  /* ---------- Planificateur ---------- */
  function planner() {
    const a = D.athlete, root = $("#planner"), cal = P.calibrate(a, D.races || []);
    root.innerHTML = `
      <h1>Planifier une course</h1>
      <p class="sub">Charge la trace GPX (export de l'organisateur) : le modèle utilise <b>ton</b> allure à plat, ta vitesse ascensionnelle, ta descente et ta fatigue calibrées sur ${D.activities.length} sorties.</p>
      <div class="card"><div class="row"><h2>1. Parcours</h2><span><button class="btn" id="demoBtn">Utiliser le parcours démo (50 km)</button> <input type="file" id="gpx" accept=".gpx"></span></div><p class="note" id="gpxInfo">Aucun parcours chargé.</p></div>
      <div class="card" style="margin-top:12px"><h2>2. Modèle athlète <span class="chip">calibré sur tes courses</span></h2><div class="form">
        <label>Allure plat de course (km/h)<input id="vflat" type="number" step="0.1" value="${cal.v_flat_kmh}"></label>
        <label>D+/h moyen en sortie vallonnée<input id="vam" type="number" step="10" value="${a.vam_mh}"></label>
        <label>Facteur descente (1 = standard)<input id="dfac" type="number" step="0.05" value="${a.descent_factor}"></label>
        <label>Exposant de fatigue b<input id="fat" type="number" step="0.005" value="${cal.b}"></label></div>
        <p class="note">${cal.mae == null ? "Moins de 4 courses ≥ 30 km-effort : valeurs issues de tes entraînements." : `Calibrage : rejoue tes ${cal.n} courses (profil synthétique à partir de la distance et du D+). Allure plat d'entraînement ${a.v_flat_kmh} km/h → de course ${cal.v_flat_kmh} km/h ; erreur moyenne ${fmt(cal.mae * 100, 1)} % (biais ${fmt(cal.bias * 100, 1)} %, sur les données d'ajustement : une vraie trace GPX sera plus précise que ce test).`}
        ${a.descent_calibrated ? "Descente calibrée sur tes pentes réelles." : "Descente non calibrée (valeur standard) : lance extract_strava_streams.py pour l'affiner."}</p></div>
      ${cal.rows.length ? `<details class="card" style="margin-top:12px"><summary><b>Voir le calibrage course par course</b></summary><div class="scroll"><table><thead><tr><th class="l">Course</th><th>Date</th><th>km</th><th>D+</th><th>Temps réel (mvt)</th><th>Modèle</th><th>Écart</th></tr></thead><tbody>${cal.rows.map((r) => `<tr><td class="l name">${esc(r.name)}</td><td>${fdate(r.date)}</td><td>${fmt(r.km, 1)}</td><td>${fmt(r.dplus)}</td><td>${dur(r.actual)}</td><td>${dur(r.predicted)}</td><td class="${Math.abs(r.predicted / r.actual - 1) > 0.1 ? "warn" : ""}">${r.predicted / r.actual > 1 ? "+" : ""}${fmt((r.predicted / r.actual - 1) * 100, 0)} %</td></tr>`).join("")}</tbody></table></div></details>` : ""}
      <div class="card" style="margin-top:12px"><h2>3. Conditions &amp; ravitaillements</h2><div class="form">
        <label>Heure de départ<input id="start" type="time" value="06:00"></label>
        <label>Température (°C)<input id="temp" type="number" value="15"></label>
        <label>Terrain<select id="tech"><option value="1">Roulant</option><option value="0.93" selected>Mixte</option><option value="0.85">Technique</option></select></label>
        <label>Lever du soleil<input id="sunrise" type="time" value="06:30"></label>
        <label>Coucher du soleil<input id="sunset" type="time" value="21:00"></label>
        <label>Malus nuit (%)<input id="night" type="number" value="10"></label>
        <label>Glucides (g/h)<input id="carbs" type="number" value="60"></label>
        <label>Eau (ml/h)<input id="fluid" type="number" value="500"></label>
        <label>Sodium (mg/h)<input id="sodium" type="number" value="500"></label></div>
        <label style="margin-top:10px">Points de passage — une ligne par ravito : <code>km ; nom ; arrêt (min) ; barrière horaire (h après le départ, optionnel)</code><textarea id="stops" placeholder="12 ; Col ; 5 ; 4.5"></textarea></label>
        <div style="margin-top:10px"><button class="btn" id="go">Calculer</button></div></div>
      <div id="res"></div>`;

    let prof = null;
    const load = (text, name) => {
      const g = P.parseGPX(text);
      prof = P.buildProfile(g.points, g.waypoints);
      $("#gpxInfo").innerHTML = `<b>${esc(g.name || name)}</b> — ${fmt(prof.totalKm, 1)} km · ${fmt(prof.dplus)} m D+ · ${fmt(prof.dminus)} m D− · ${fmt(prof.totalKm + prof.dplus / 100, 0)} km-effort`;
      $("#stops").value = prof.waypoints.map((w) => `${w.km.toFixed(1)} ; ${w.name} ; 3`).join("\n");
      run();
    };
    $("#gpx").onchange = async (e) => { const f = e.target.files[0]; if (f) load(await f.text(), f.name); };
    $("#demoBtn").onclick = async () => { try { load(await (await fetch("sample/demo-50k.gpx")).text(), "Démo"); } catch (e) { $("#gpxInfo").textContent = "Le parcours démo nécessite le serveur : python -m trailboard serve"; } };
    $("#go").onclick = run;

    const hm = (v) => { const [h, m] = v.split(":").map(Number); return h + m / 60; };
    function run() {
      if (!prof) return;
      const stops = $("#stops").value.split("\n").map((l) => l.split(";").map((x) => x.trim())).filter((p) => p[0] && !isNaN(+p[0]) && +p[0] < prof.totalKm)
        .map((p) => ({ km: +p[0], name: p[1] || `km ${p[0]}`, stopMin: +p[2] || 0, cutoffH: p[3] ? +p[3] : undefined }));
      const ath = { ...a, v_flat_kmh: +$("#vflat").value, vam_mh: +$("#vam").value, descent_factor: +$("#dfac").value, fatigue_b: +$("#fat").value };
      const opts = { stops, startH: hm($("#start").value), tempC: +$("#temp").value, technical: +$("#tech").value, sunrise: hm($("#sunrise").value), sunset: hm($("#sunset").value), nightFactor: 1 - $("#night").value / 100 };
      const nut = { carbsPerH: +$("#carbs").value, fluidPerH: +$("#fluid").value, sodiumPerH: +$("#sodium").value };
      const sc = P.scenarios(prof, ath, opts), main = sc[1], legs = P.legs(prof, main.res, ath, nut);
      const ready = P.readiness(prof, a), ct = main.res.classTime;
      const icon = { ok: ["✓", "good"], warn: ["!", "warn"], risk: ["✕", "risk"] };
      $("#res").innerHTML = `
        <div class="scen" style="margin-top:12px">${sc.map((s) => `<div class="card ${s.id === "cible" ? "main" : ""}"><div class="l">${s.label}</div><div class="big">${dur(s.res.total)}</div><div class="n note">arrivée ${P.fmtClock(opts.startH * 3600 + s.res.total)} · ${pace(prof.totalKm / (s.res.moving / 3600))}/km en mouvement</div></div>`).join("")}</div>
        <div class="card" style="margin-top:12px"><h2>Profil &amp; passages (scénario cible)</h2><div id="elev"></div>
          <p class="note">Temps en mouvement : montée ${dur(ct.montee)} (${fmt(ct.montee / main.res.moving * 100)} %) · plat ${dur(ct.plat)} (${fmt(ct.plat / main.res.moving * 100)} %) · descente ${dur(ct.descente)} (${fmt(ct.descente / main.res.moving * 100)} %) · arrêts ${dur(main.res.stopped)}.</p></div>
        <div class="card" style="margin-top:12px"><div class="row"><h2>Plan de passage &amp; ravitaillement</h2><button class="btn sec" id="csv">Exporter CSV</button></div><div class="scroll"><table><thead><tr><th class="l">Section</th><th>km</th><th>Dist.</th><th>D+</th><th>D−</th><th>Durée</th><th>Allure</th><th>Arrivée</th><th>Heure</th><th>Barrière</th><th>Glucides</th><th>Eau</th><th>Sodium</th></tr></thead><tbody>
        ${legs.map((l) => { const m = l.cutoffH != null ? l.cutoffH * 3600 - l.arrival : null; return `<tr><td class="l">${esc(l.from)} → ${esc(l.to)}</td><td>${fmt(l.km, 1)}</td><td>${fmt(l.legKm, 1)}</td><td>${fmt(l.dplus)}</td><td>${fmt(l.dminus)}</td><td>${dur(l.duration)}</td><td>${Math.floor(l.pace)}:${String(Math.round((l.pace % 1) * 60) % 60).padStart(2, "0")}/km</td><td>${dur(l.arrival)}</td><td>${P.fmtClock(l.clock)}</td><td class="${m == null ? "" : m < 1800 ? "risk" : m < 5400 ? "warn" : "good"}">${m == null ? "–" : (m < 0 ? "✕ " : "") + "marge " + dur(Math.abs(m))}</td><td>${l.carbs} g</td><td>${l.fluid} ml</td><td>${l.sodium} mg</td></tr>`; }).join("")}</tbody></table></div>
          <p class="note">Nutrition = besoin de chaque section ; emporte au moins ça entre deux ravitos. Totaux : ${fmt(legs.reduce((s, l) => s + l.carbs, 0))} g glucides · ${fmt(legs.reduce((s, l) => s + l.fluid, 0) / 1000, 1)} L d'eau.</p></div>
        <div class="card" style="margin-top:12px"><h2>Est-ce réaliste ? (course vs ton historique)</h2>${ready.map((r) => `<p class="insight"><b class="${icon[r.level][1]}">${icon[r.level][0]} ${r.label}</b> : ${r.value} — ${r.text}</p>`).join("")}</div>`;
      const label = (s) => dur(s);
      const marks = legs.slice(0, -1).map((l) => ({ km: l.km, label: P.fmtClock(l.clock) }));
      marks._tip = (km) => `passage cible : ${dur(P.timeAtKm(prof, main.res, km))}`;
      Charts.elevation($("#elev"), { profile: prof, marks, label: "Profil altimétrique de la course" });
      $("#csv").onclick = () => {
        const rows = [["section", "km", "distance_km", "dplus", "dminus", "duree", "arrivee_cumulee", "heure", "glucides_g", "eau_ml", "sodium_mg"]]
          .concat(legs.map((l) => [`${l.from} -> ${l.to}`, l.km.toFixed(1), l.legKm.toFixed(1), Math.round(l.dplus), Math.round(l.dminus), dur(l.duration), dur(l.arrival), P.fmtClock(l.clock), l.carbs, l.fluid, l.sodium]));
        const u = URL.createObjectURL(new Blob([rows.map((r) => r.join(";")).join("\n")], { type: "text/csv" }));
        Object.assign(document.createElement("a"), { href: u, download: "plan-de-course.csv" }).click();
      };
    }
  }

  /* ---------- Méthodologie ---------- */
  function method() {
    const S = D.scales, row = (k, l, def) => `<tr><td class="l"><b>${l}</b></td><td class="l" style="white-space:normal">${def}</td><td>${S[k][0]} → ${S[k][1]}</td></tr>`;
    $("#method").innerHTML = `<h1>Méthodologie</h1><div class="card meth">
      <h3>Kilomètre-effort</h3><p><code>km-effort = distance (km) + D+ (m) / 100</code>. Convention du trail : 100 m de montée « coûtent » 1 km de plat. Permet de comparer une sortie plate et une sortie de montagne. La <b>vitesse équivalent-plat</b> = km-effort / heures.</p>
      <h3>Dimensions du profil (score 0-100 = position entre les deux repères)</h3>
      <div class="scroll"><table><thead><tr><th class="l">Dimension</th><th class="l">Définition</th><th>Repères 0 → 100</th></tr></thead><tbody>
      ${row("vitesse", "Vitesse", "Percentile 90 de l'allure moyenne (km/h) sur sorties de 5 à 25 km et ≤ 20 m D+/km, 12 derniers mois.")}
      ${row("endurance", "Endurance", "Plus grand km-effort d'une sortie unique sur 12 mois.")}
      ${row("montee", "Montée", "Percentile 75 du D+/h sur sorties vallonnées (≥ 50 m D+/km, ≥ 5 km). Approximation de ta vitesse ascensionnelle (VAM).")}
      ${row("descente", "Descente", "Idéal : vitesse sur pentes &lt; −8 % ÷ vitesse à plat (nécessite les flux Strava). À défaut : percentile 75 de la vitesse max sur sorties vallonnées (km/h) — indicatif seulement.")}
      ${row("resistance", "Résistance", "Vitesse-effort (percentile 75) des sorties ≥ 3 h ÷ celle des sorties de 1-2 h : capacité à ne pas ralentir quand la durée augmente.")}
      ${row("regularite", "Régularité", "Part des 26 dernières semaines avec au moins 3 sorties.")}
      ${row("volume", "Volume", "km-effort moyen par semaine sur les 12 dernières semaines.")}</tbody></table></div>
      <p class="note">Les repères sont des conventions personnalisables dans <code>trailboard/config.py</code>.</p>
      <h3>Charge d'entraînement (CTL / ATL / TSB)</h3><p>Charge quotidienne = km-effort du jour. <b>CTL</b> (fitness) = moyenne exponentielle sur 42 jours ; <b>ATL</b> (fatigue) sur 7 jours ; <b>TSB</b> (forme) = CTL − ATL de la veille. TSB &gt; +5 : frais ; −10 à +5 : équilibré ; −25 à −10 : chargé ; &lt; −25 : risque de surmenage. (Modèle de Banister, sans fréquence cardiaque pour l'instant.)</p>
      <h3>Modèle du planificateur</h3><ul>
      <li><b>Vitesse par pente</b> : coût énergétique de la course de Minetti et al. (2002), mis à l'échelle de ton allure à plat.</li>
      <li><b>Montée raide</b> (&gt; 6 %) : plafonnée par ta vitesse ascensionnelle (≈ 1,8 × ton D+/h moyen, car les sorties incluent plat et descente).</li>
      <li><b>Descente</b> : gain/perte de Minetti pondéré par ton facteur descente, puis malus de terrain technique.</li>
      <li><b>Fatigue</b> : vitesse × (t / 1,5 h)<sup>−(b−1)</sup>, avec b (borné à 1,02-1,20) ajusté, <b>avec ton allure plat de course</b>, en rejouant tes courses passées pour minimiser l'écart de temps. Ce calibrage corrige le biais classique « allure d'entraînement trop optimiste ».</li>
      <li><b>Chaleur</b> : −1 % par °C au-dessus de 15 °C (plancher −20 %). <b>Nuit</b> : malus choisi entre coucher et lever du soleil.</li>
      <li><b>Scénarios</b> : optimiste +6 % / prudent −8 % d'effort sur la vitesse.</li></ul>
      <h3>Données</h3><p>Strava (<code>extract_strava.py</code>, seed CSV) et RunMotion Coach (CSV/GPX/TCX déposés dans <code>imports/runmotion/</code>) sont fusionnés ; un doublon (même jour, distance ±5 %) garde la version Strava.</p></div>`;
  }

  show(location.hash.slice(1) && document.getElementById(location.hash.slice(1)) ? location.hash.slice(1) : "overview");
})();
