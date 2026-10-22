const test = require("node:test");
const assert = require("node:assert");
const fs = require("fs");
const P = require("../web/js/planner.js");

const athlete = { v_flat_kmh: 10.2, vam_mh: 440, descent_factor: 1, fatigue_b: 1.15, longest_km_effort: 187, longest_dplus_m: 6093, max_weekly_km_effort_12m: 200 };
const gpx = P.parseGPX(fs.readFileSync(__dirname + "/../web/sample/demo-50k.gpx", "utf8"));
const prof = P.buildProfile(gpx.points, gpx.waypoints);

test("parse + profil", () => {
  assert.ok(gpx.points.length > 400);
  assert.strictEqual(gpx.waypoints.length, 3);
  assert.ok(Math.abs(prof.totalKm - 50) < 1);
  assert.ok(prof.dplus > 1500 && prof.dplus < 6000, prof.dplus);
  assert.deepStrictEqual(prof.waypoints.map((w) => Math.round(w.km)), [12, 27, 39]);
});

test("Minetti : plat = 3.6, montée coûte plus cher, légère descente moins", () => {
  assert.ok(Math.abs(P.minetti(0) - 3.6) < 1e-9);
  assert.ok(P.minetti(0.2) > P.minetti(0));
  assert.ok(P.minetti(-0.1) < P.minetti(0));
});

test("simulation cohérente et monotone", () => {
  const stops = prof.waypoints.map((w) => ({ km: w.km, name: w.name, stopMin: 5 }));
  const [opt, cib, pru] = P.scenarios(prof, athlete, { stops });
  assert.ok(opt.res.total < cib.res.total && cib.res.total < pru.res.total);
  assert.strictEqual(cib.res.stopped, 15 * 60);
  // 50 km / ~2500 D+ -> entre 6 h et 14 h pour 10 km/h à plat
  assert.ok(cib.res.total / 3600 > 6 && cib.res.total / 3600 < 14, cib.res.total / 3600);
  const l = P.legs(prof, cib.res, athlete, { carbsPerH: 60, fluidPerH: 500, sodiumPerH: 500 });
  assert.strictEqual(l.length, 4);
  const sum = l.reduce((s, x) => s + x.duration, 0);
  assert.ok(Math.abs(sum + cib.res.stopped - cib.res.total) < 1, `${sum} ${cib.res.stopped} ${cib.res.total}`);
});

test("plus de fatigue, de chaleur ou de technicité = plus lent", () => {
  const base = P.simulate(prof, athlete, {}).total;
  assert.ok(P.simulate(prof, { ...athlete, fatigue_b: 1.3 }, {}).total > base);
  assert.ok(P.simulate(prof, athlete, { tempC: 30 }).total > base);
  assert.ok(P.simulate(prof, athlete, { technical: 0.85 }).total > base);
});

test("readiness", () => {
  const r = P.readiness(prof, athlete);
  assert.ok(r.every((x) => x.level === "ok"));
});

test("calibrage : retrouve des temps de course simulés", () => {
  const truth = { ...athlete, v_flat_kmh: 10, fatigue_b: 1.12 };
  const races = [[40, 1200], [60, 2500], [80, 3000], [100, 4000], [45, 800]].map(([km, dp], i) => ({
    name: "r" + i, date: "2025-01-01", distance_km: km, dplus_m: dp,
    moving_seconds: P.simulate(P.syntheticProfile(km, dp), truth, { technical: 0.93 }).total,
  }));
  const c = P.calibrate({ ...athlete, v_flat_kmh: 11.5 }, races);
  assert.ok(c.mae < 0.02, c.mae);
});
