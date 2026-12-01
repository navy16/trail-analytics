import math
from datetime import datetime, timezone, timedelta

import numpy as np
import pandas as pd
import pytest

from trailpacer import gpx, terrain
from trailpacer.model import PersonalModel, grade_factor, fit_from_streams
from trailpacer.planner import plan, sun_elevation, km_splits


def make_gpx(path, km=20.0, seed=0, noise=0.0, noise_zone=None):
    """Parcours synthétique : deux bosses + un tronçon sinueux accidenté entre 10 et 14 km."""
    rng = np.random.default_rng(seed)
    n = int(km * 1000 / 10)
    d = np.arange(n) * 10.0
    ele = 400 + 300 * np.sin(d / 3500) + 150 * np.sin(d / 1500)
    lat = 45.0 + d * 1e-5 * 0.9
    lon = 6.0 + 0.00005 * np.sin(d / 40.0) * ((d > 10000) & (d < 14000))
    if noise:
        mask = np.ones(n, bool) if noise_zone is None else (d > noise_zone[0]) & (d < noise_zone[1])
        ele = ele + rng.normal(0, noise, n) * mask
    pts = "".join(f'<trkpt lat="{a:.6f}" lon="{b:.6f}"><ele>{e:.1f}</ele></trkpt>' for a, b, e in zip(lat, lon, ele))
    path.write_text(f'<?xml version="1.0"?><gpx xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>{pts}</trkseg></trk></gpx>')
    return path


def test_resample_distance_and_gain(tmp_path):
    c = gpx.resample(gpx.read_gpx(make_gpx(tmp_path / "a.gpx")))
    assert abs(c.dist_m.iloc[-1] / 1000 - 20 * 0.9 * 1.0) < 3  # ~ distance projetée
    g, l = gpx.elevation_gain(c.ele.values)
    assert g > 100 and l > 100


def test_noise_inflates_raw_gain_but_smoothing_helps(tmp_path):
    clean = gpx.resample(gpx.read_gpx(make_gpx(tmp_path / "c.gpx")))
    noisy = gpx.resample(gpx.read_gpx(make_gpx(tmp_path / "n.gpx", noise=3.0)))
    raw_noisy = np.clip(np.diff(noisy.ele_raw.values), 0, None).sum()
    smooth_noisy, _ = gpx.elevation_gain(noisy.ele.values)
    smooth_clean, _ = gpx.elevation_gain(clean.ele.values)
    assert smooth_noisy < raw_noisy
    assert abs(smooth_noisy - smooth_clean) / smooth_clean < 0.25


def test_technical_section_scores_higher(tmp_path):
    c = gpx.resample(gpx.read_gpx(make_gpx(tmp_path / "t.gpx", noise=1.5, noise_zone=(10000, 14000))))
    s = terrain.tech_score(terrain.gpx_features(c))
    tech_zone = s[(c.dist_m > 10500) & (c.dist_m < 13500)].mean()
    rest = s[(c.dist_m < 8000)].mean()
    assert tech_zone > rest + 0.1


def test_osm_prior():
    assert terrain.osm_tech_prior({"highway": "residential", "surface": "asphalt"}) == 0.0
    assert terrain.osm_tech_prior({"highway": "path", "sac_scale": "demanding_mountain_hiking"}) == 0.8
    assert terrain.osm_tech_prior({"foo": "bar"}) is None


def test_grade_factor_shape():
    assert grade_factor(0.0) == pytest.approx(1.0)
    assert grade_factor(0.10) < 0.65         # montée : bien plus lent
    assert grade_factor(-0.10) > 1.1         # descente douce : plus rapide


def test_sun_elevation_day_night():
    noon = datetime(2026, 10, 2, 12, 0, tzinfo=timezone(timedelta(hours=2)))
    midnight = datetime(2026, 10, 3, 1, 0, tzinfo=timezone(timedelta(hours=2)))
    assert sun_elevation(42.5, 3.0, noon) > 30
    assert sun_elevation(42.5, 3.0, midnight) < -20


def run_plan(tmp_path, start, model=None, tech_val=0.0, temp=None):
    c = gpx.resample(gpx.read_gpx(make_gpx(tmp_path / "p.gpx")))
    return plan(c, np.full(len(c), tech_val), model or PersonalModel(), start, temp_c=temp)


def test_plan_monotone_and_night_slower(tmp_path):
    tz = timezone(timedelta(hours=2))
    day = run_plan(tmp_path, datetime(2026, 10, 2, 9, 0, tzinfo=tz))
    night = run_plan(tmp_path, datetime(2026, 10, 2, 22, 0, tzinfo=tz))
    assert (np.diff(day.elapsed_s) > 0).all()
    assert night.elapsed_s.iloc[-1] > day.elapsed_s.iloc[-1]
    assert night.is_night.mean() > 0.5 and day.is_night.mean() == 0


def test_heat_and_technicality_slow_down(tmp_path):
    start = datetime(2026, 10, 2, 9, 0, tzinfo=timezone(timedelta(hours=2)))
    base = run_plan(tmp_path, start).elapsed_s.iloc[-1]
    assert run_plan(tmp_path, start, temp=28).elapsed_s.iloc[-1] > base * 1.05
    assert run_plan(tmp_path, start, tech_val=0.8).elapsed_s.iloc[-1] > base * 1.1


def test_fatigue_slows_second_half(tmp_path):
    start = datetime(2026, 10, 2, 9, 0, tzinfo=timezone(timedelta(hours=2)))
    tired = PersonalModel(fatigue_per_h=0.03)
    fresh = PersonalModel(fatigue_per_h=0.0)
    assert (run_plan(tmp_path, start, tired).elapsed_s.iloc[-1]
            > run_plan(tmp_path, start, fresh).elapsed_s.iloc[-1])


def test_km_splits_sum(tmp_path):
    start = datetime(2026, 10, 2, 9, 0, tzinfo=timezone(timedelta(hours=2)))
    res = run_plan(tmp_path, start)
    sp = km_splits(res)
    assert sp.split_s.sum() == pytest.approx(res.elapsed_s.max(), rel=0.01)


def test_fit_recovers_parameters():
    """Données simulées avec flat_speed=3.4, vam=800 : le fit doit s'en approcher."""
    rng = np.random.default_rng(1)
    t = np.arange(0, 6 * 3600, 5.0)
    grade = np.clip(0.12 * np.sin(t / 900) + rng.normal(0, 0.01, len(t)), -0.3, 0.35)
    truth = PersonalModel(flat_speed=3.4, vam=800, fatigue_per_h=0.02)
    v = truth.base_speed(grade, np.zeros(len(t))) * np.array([truth.fatigue_mult(x) for x in t])
    v = v * rng.normal(1, 0.03, len(t))
    df = pd.DataFrame({"time": t, "velocity_smooth": v, "grade_smooth": grade * 100,
                       "altitude": 0.0, "distance": np.cumsum(v * 5.0)})
    m = fit_from_streams([df])
    assert abs(m.flat_speed - 3.4) / 3.4 < 0.15
    assert 0.003 < m.fatigue_per_h < 0.045


def test_vam_caps_steep_climbs_only():
    m = PersonalModel(flat_speed=3.0, vam=600)
    g = np.array([0.02, 0.20, 0.35])
    v = m.base_speed(g, np.zeros(3))
    run = 3.0 * grade_factor(g)
    assert v[0] == pytest.approx(run[0])                # pente douce : pas de plafond
    assert v[1] * 0.20 * 3600 <= 600 + 1e-6              # plafond de vitesse verticale respecté
    assert v[2] * 0.35 * 3600 <= 600 + 1e-6
    assert (v <= run + 1e-9).all()                        # le plafond ne peut qu'abaisser la vitesse
