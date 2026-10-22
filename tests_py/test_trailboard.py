import pandas as pd
import pytest

from trailboard import loaders, metrics, profile
from trailboard.build import ROOT, build


def df_of(rows):
    d = pd.DataFrame(rows, columns=["distance_km", "duration_seconds", "elevation_gain_m", "date", "name"])
    d["activity_id"] = [str(i) for i in range(len(d))]
    d["source"] = "strava"
    d["average_speed_kmh"] = d["distance_km"] / (d["duration_seconds"] / 3600)
    d["max_speed_kmh"] = d["average_speed_kmh"] * 1.6
    d["date"] = pd.to_datetime(d["date"])
    return metrics.enrich(d)


def test_km_effort_and_eq_speed():
    d = df_of([[10, 3600, 500, "2026-01-01", "x"]])
    assert d.km_effort[0] == 15
    assert d.eq_speed_kmh[0] == 15


def test_score_scale_clips():
    assert profile.score(9.0, "vitesse") == 0
    assert profile.score(16.0, "vitesse") == 100
    assert profile.score(100.0, "vitesse") == 100
    assert profile.score(None, "vitesse") is None


def test_load_series_tsb_negative_after_block():
    d = df_of([[20, 7200, 1000, f"2026-01-{i:02d}", "x"] for i in range(1, 8)])
    ls = metrics.load_series(d, pd.Timestamp("2026-01-08"))
    assert ls.atl.iloc[-1] > ls.ctl.iloc[-1] and ls.tsb.iloc[-1] < 0


def test_generic_names_are_not_races():
    d = df_of([[50, 20000, 1000, "2026-01-01", "Trail le matin"], [50, 20000, 1000, "2026-01-02", "Ultra du Mont"],
               [50, 20000, 1000, "2026-01-03", "Afternoon Trail Run"]])
    assert d.is_race.tolist() == [False, True, False]


def test_dedupe_runmotion_vs_strava():
    s = loaders.load_strava(ROOT / "seeds" / "strava_activities.csv").head(3)
    rm = s.copy()
    rm["source"], rm["activity_id"] = "runmotion", "rm-1"
    rm.iloc[0, rm.columns.get_loc("distance_km")] *= 2           # pas un doublon
    merged = loaders.merge_sources(s, rm)
    assert len(merged) == 4 and (merged.source == "runmotion").sum() == 1


def test_runmotion_csv_french_headers(tmp_path):
    f = tmp_path / "rm.csv"
    f.write_text("Date;Titre;Distance (km);Durée;D+\n2026-03-01;Sortie longue;21,5;02:10:00;800\n", encoding="utf-8")
    d = loaders.load_runmotion_csv(f)
    assert d.distance_km[0] == 21.5 and d.duration_seconds[0] == 7800 and d.elevation_gain_m[0] == 800


def test_gpx_import(tmp_path):
    pts = "".join(f'<trkpt lat="45.{i:03d}" lon="6.0"><ele>{100 + 10 * i}</ele><time>2026-03-01T08:{i:02d}:00Z</time></trkpt>' for i in range(30))
    (tmp_path / "a.gpx").write_text(f"<gpx><trk><trkseg>{pts}</trkseg></trk></gpx>")
    d = loaders.load_runmotion_dir(tmp_path)
    assert len(d) == 1 and d.elevation_gain_m[0] > 250 and d.distance_km[0] > 2


def test_full_build_on_seed():
    data = build("2026-07-12")
    assert len(data["profile"]["dimensions"]) == 7
    assert all(0 <= (x["score"] or 0) <= 100 for x in data["profile"]["dimensions"])
    assert data["athlete"]["v_flat_kmh"] > 5 and 1.02 <= data["athlete"]["fatigue_b"] <= 1.15
    assert data["races"] and data["kpis"]["km_12m"] > 0


def test_grade_bins_and_descent_ratio():
    import numpy as np
    from extract_strava_streams import grade_bins
    # 3 km de descente à -12 % à 4 m/s, puis 3 km de plat à 3 m/s
    d = np.arange(0, 6001, 10.0)
    z = np.where(d <= 3000, -0.12 * d, -360.0)
    t = np.where(d <= 3000, d / 4, 750 + (d - 3000) / 3)
    g = grade_bins(d, z, t)
    assert set(g.grade_bin) == {1, 3}   # -15..-8 % et ±3 %
    g["activity_id"] = "a"
    ratio = profile.descent_ratio(g, {"a"})
    assert ratio == pytest.approx(4 / 3, rel=0.05)
