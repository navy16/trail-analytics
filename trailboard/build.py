"""Construit web/data/dashboard.js à partir des seeds et imports."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from . import loaders, metrics, model, profile
from .config import SCALES

ROOT = Path(__file__).resolve().parent.parent


def _records(df: pd.DataFrame) -> list[dict]:
    out = df.copy()
    out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    cols = ["activity_id", "source", "name", "date", "distance_km", "duration_seconds", "elevation_gain_m",
            "average_speed_kmh", "max_speed_kmh", "avg_hr", "km_effort", "eq_speed_kmh", "dplus_per_km", "vam_mh", "is_race"]
    out = out[cols].round(2)
    return json.loads(out.to_json(orient="records"))


def build(as_of: str | None = None, root: Path = ROOT) -> dict:
    as_of_ts = pd.Timestamp(as_of) if as_of else pd.Timestamp.today().normalize()
    strava = loaders.load_strava(root / "seeds" / "strava_activities.csv")
    rm_dir = root / "imports" / "runmotion"
    runmotion = loaders.load_runmotion_dir(rm_dir) if rm_dir.exists() else pd.DataFrame(columns=loaders.COLUMNS)
    df = loaders.merge_sources(strava, runmotion)
    df = metrics.enrich(df)
    df = df[df["date"] <= as_of_ts]

    grade_path = root / "imports" / "strava_grade_profile.csv"
    grade = pd.read_csv(grade_path) if grade_path.exists() else None

    weekly = metrics.weekly(df, as_of_ts)
    ls = metrics.load_series(df, as_of_ts)
    athlete = model.athlete_model(df, as_of_ts, grade)
    athlete["max_weekly_km_effort_12m"] = round(float(weekly.tail(52)["km_effort"].max()), 1)

    last = ls.iloc[-1] if len(ls) else None
    last_date = df["date"].max()
    last12 = df[df["date"] > as_of_ts - pd.DateOffset(months=12)]
    last4w = df[df["date"] > as_of_ts - pd.Timedelta(weeks=4)]
    wk = weekly.copy()
    wk["week"] = wk["week"].dt.strftime("%Y-%m-%d")

    data = {
        "generated_for": as_of_ts.strftime("%Y-%m-%d"),
        "sources": df["source"].value_counts().to_dict(),
        "kpis": {
            "last_activity": last_date.strftime("%Y-%m-%d") if pd.notna(last_date) else None,
            "days_since_last": int((as_of_ts - last_date).days) if pd.notna(last_date) else None,
            "km_12m": round(last12["distance_km"].sum()), "dplus_12m": round(last12["elevation_gain_m"].sum()),
            "hours_12m": round(last12["hours"].sum()), "sessions_12m": len(last12),
            "km_4w": round(last4w["distance_km"].sum(), 1), "dplus_4w": round(last4w["elevation_gain_m"].sum()),
            "ctl": round(float(last["ctl"]), 1) if last is not None else 0,
            "atl": round(float(last["atl"]), 1) if last is not None else 0,
            "tsb": round(float(last["ctl"] - last["atl"]), 1) if last is not None else 0,
        },
        "profile": profile.profile(df, as_of_ts, grade),
        "athlete": athlete,
        "scales": {k: list(v) for k, v in SCALES.items()},
        "weekly": json.loads(wk.round(1).to_json(orient="records")),
        "load": [{"d": r.date.strftime("%Y-%m-%d"), "ctl": round(r.ctl, 1), "atl": round(r.atl, 1), "tsb": round(r.tsb, 1)}
                 for r in ls.iloc[::3].itertuples()],
        "records": metrics.best_by_effort_band(df),
        "races": [{"name": r.name, "date": r.date.strftime("%Y-%m-%d"), "distance_km": round(r.distance_km, 2),
                   "dplus_m": round(r.elevation_gain_m), "moving_seconds": int(r.duration_seconds)}
                  for r in df[df["is_race"]].itertuples()],
        "activities": _records(df),
    }
    return data


def write(data: dict, root: Path = ROOT) -> Path:
    out = root / "web" / "data" / "dashboard.js"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("window.TRAIL_DATA = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    return out
