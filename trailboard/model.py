"""Modèle athlète calibré sur l'historique, consommé par le planificateur de course (web/js/planner.js)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .profile import descent_ratio, minetti_cost, _q


def riegel_exponent(df: pd.DataFrame) -> float:
    """Exposant de fatigue b : t ∝ km_effort^b, ajusté sur l'enveloppe des meilleures perfs par bande."""
    d = df[df["km_effort"] >= 8]
    if len(d) < 15:
        return 1.07
    edges = np.geomspace(d["km_effort"].min(), d["km_effort"].max() + 1e-6, 7)
    pts = []
    for lo, hi in zip(edges, edges[1:]):
        sub = d[(d["km_effort"] >= lo) & (d["km_effort"] < hi)]
        if len(sub) >= 3:
            ke = sub["km_effort"].median()
            best_hours = ke / sub["eq_speed_kmh"].quantile(0.9)   # temps au meilleur régime de la bande
            pts.append((np.log(ke), np.log(best_hours)))
    if len(pts) < 4:
        return 1.07
    x, y = zip(*pts)
    b = float(np.polyfit(x, y, 1)[0])
    return round(min(1.15, max(1.02, b)), 3)


def athlete_model(df: pd.DataFrame, as_of: pd.Timestamp, grade: pd.DataFrame | None = None) -> dict:
    cur = df[df["date"] > as_of - pd.DateOffset(months=12)]
    src = cur if len(cur) >= 20 else df
    flat = src[src.distance_km.between(8, 30) & (src.dplus_per_km <= 15)]
    v_flat = _q(flat["average_speed_kmh"], 0.75, 3) or _q(src["eq_speed_kmh"], 0.75, 3) or 9.0
    steep = src[(src.dplus_per_km >= 50) & (src.distance_km >= 8)]
    vam = _q(steep["vam_mh"], 0.70, 3) or 500.0

    ratio = descent_ratio(grade, set(src["activity_id"].astype(str)))
    expected = minetti_cost(0.0) / minetti_cost(-0.12)
    descent_factor = float(np.clip(ratio / expected, 0.6, 1.4)) if ratio else 1.0
    return {
        "v_flat_kmh": round(v_flat, 2),
        "vam_mh": round(vam),
        "descent_factor": round(descent_factor, 2),
        "descent_calibrated": bool(ratio),
        "fatigue_b": riegel_exponent(src if len(src) > 40 else df),
        "longest_km_effort": round(float(df["km_effort"].max()), 1),
        "longest_dplus_m": round(float(df["elevation_gain_m"].max())),
        "longest_distance_km": round(float(df["distance_km"].max()), 1),
        "max_weekly_km_effort_12m": 0.0,  # complété par build.py
    }
