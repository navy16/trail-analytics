"""Profil de coureur : 7 dimensions notées 0-100, avec tendance et explications."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .config import LABELS, SCALES

GRADE_EDGES = [-15, -8, -3, 3, 8, 15]  # % ; 7 classes de pente (0 = descente raide … 6 = montée raide)


def minetti_cost(g: float) -> float:
    """Coût énergétique de la course (J/kg/m) en fonction de la pente g (fraction). Minetti et al. 2002."""
    g = max(-0.45, min(0.45, g))
    return 155.4 * g**5 - 30.4 * g**4 - 43.3 * g**3 + 46.3 * g**2 + 19.5 * g + 3.6


def score(value: float | None, key: str) -> float | None:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    lo, hi = SCALES[key]
    return round(float(np.clip((value - lo) / (hi - lo), 0, 1)) * 100, 1)


def _q(s: pd.Series, q: float, min_n: int) -> float | None:
    s = s.dropna()
    return float(s.quantile(q)) if len(s) >= min_n else None


def descent_ratio(grade: pd.DataFrame | None, ids: set[str]) -> float | None:
    """Vitesse en descente (< -8 %) / vitesse à plat (±3 %), agrégée sur les sorties fournies."""
    if grade is None or grade.empty:
        return None
    g = grade[grade["activity_id"].astype(str).isin(ids)]
    def speed(bins):
        s = g[g["grade_bin"].isin(bins)]
        return s["dist_m"].sum() / s["time_s"].sum() if s["time_s"].sum() > 600 else None
    down, flat = speed([0, 1]), speed([3])
    return down / flat if down and flat else None


def raw_metrics(df: pd.DataFrame, grade: pd.DataFrame | None = None) -> dict[str, float | None]:
    """Valeurs brutes des dimensions sur le jeu d'activités fourni (déjà fenêtré)."""
    fast = df[(df.distance_km.between(5, 25)) & (df.dplus_per_km <= 20)]
    vitesse = _q(fast["average_speed_kmh"], 0.9, 3)
    if vitesse is None:
        vitesse = _q(df[(df.distance_km.between(5, 25)) & (df.dplus_per_km <= 40)]["eq_speed_kmh"], 0.9, 3)

    hilly = df[(df.dplus_per_km >= 50) & (df.distance_km >= 5)]
    montee = _q(hilly["vam_mh"], 0.75, 3)

    ratio = descent_ratio(grade, set(df["activity_id"].astype(str)))
    descente_src = "pente"
    if ratio is not None:
        descente = ratio
    else:
        descente_src = "proxy"
        descente = _q(df[(df.dplus_per_km >= 40) & (df.distance_km >= 5)]["max_speed_kmh"], 0.75, 3)

    med = _q(df[df.hours.between(1, 2)]["eq_speed_kmh"], 0.75, 4)
    lng = _q(df[df.hours >= 3]["eq_speed_kmh"], 0.75, 2)
    resistance = lng / med if med and lng else None

    return {
        "vitesse": vitesse,
        "endurance": float(df["km_effort"].max()) if len(df) else None,
        "montee": montee,
        "descente": descente,
        "descente_src": descente_src,
        "resistance": resistance,
    }


def profile(df: pd.DataFrame, as_of: pd.Timestamp, grade: pd.DataFrame | None = None) -> dict:
    cur = df[df["date"] > as_of - pd.DateOffset(months=12)]
    prev = df[(df["date"] <= as_of - pd.DateOffset(months=12)) & (df["date"] > as_of - pd.DateOffset(months=24))]

    def full(window: pd.DataFrame, end: pd.Timestamp) -> dict:
        m = raw_metrics(window, grade)
        # régularité / volume : fenêtres glissantes se terminant à `end`
        d26 = df[(df["date"] > end - pd.Timedelta(weeks=26)) & (df["date"] <= end)].copy()
        wk = d26["date"].dt.to_period("W-SUN").value_counts()
        m["regularite"] = float((wk >= 3).sum() / 26)
        d12 = df[(df["date"] > end - pd.Timedelta(weeks=12)) & (df["date"] <= end)]
        m["volume"] = float(d12["km_effort"].sum() / 12)
        return m

    now, before = full(cur, as_of), full(prev, as_of - pd.DateOffset(months=12))
    dims = []
    for key in ["vitesse", "endurance", "montee", "descente", "resistance", "regularite", "volume"]:
        s, s0 = score(now[key], key), score(before[key], key)
        dims.append({
            "key": key, "label": LABELS[key], "value": None if now[key] is None else round(now[key], 3),
            "score": s, "previous_score": s0,
            "trend": None if s is None or s0 is None else round(s - s0, 1),
            "confidence": "faible" if key == "descente" and now["descente_src"] == "proxy" else "ok",
        })
    for d in dims:
        d["insight"] = insight(d, now)
    # une mesure à faible confiance (proxy) n'est pas classée parmi forces/faiblesses
    scored = [d for d in dims if d["score"] is not None and d["confidence"] == "ok"]
    scored.sort(key=lambda d: d["score"], reverse=True)
    return {
        "dimensions": dims,
        "strengths": [d["key"] for d in scored[:2]],
        "weaknesses": [d["key"] for d in scored[-2:][::-1]],
    }


def _lvl(s: float) -> str:
    return "point fort" if s >= 65 else "correct" if s >= 40 else "point faible"


def insight(d: dict, raw: dict) -> str:
    """Phrase en français qui explique la mesure."""
    k, v, s = d["key"], d["value"], d["score"]
    if s is None:
        return {
            "resistance": "Pas assez de sorties longues (≥ 3 h) sur 12 mois pour mesurer ta résistance.",
            "descente": "Données insuffisantes : lance extract_strava_streams.py pour mesurer ta vitesse réelle en descente.",
        }.get(k, "Données insuffisantes sur 12 mois.")
    t = ""
    if d["trend"] is not None and abs(d["trend"]) >= 3:
        t = f" Tendance : {'+' if d['trend'] > 0 else ''}{d['trend']:.0f} pts vs l'an dernier."
    base = {
        "vitesse": f"Allure moyenne de {v:.1f} km/h sur tes sorties rapides et plates (P90, 5-25 km).",
        "endurance": f"Ta plus longue sortie des 12 derniers mois vaut {v:.0f} km-effort.",
        "montee": f"Tu grimpes à ~{v:.0f} m D+/h sur tes sorties vallonnées (P75).",
        "descente": (f"Tu descends {v:.2f}× plus vite qu'à plat (pentes < -8 %)."
                     if raw.get("descente_src") == "pente" else
                     f"Vitesse de pointe typique de {v:.0f} km/h sur sorties vallonnées (indicatif, faible confiance)."),
        "resistance": f"Sur sorties ≥ 3 h tu gardes {v*100:.0f} % de ta vitesse-effort des sorties de 1-2 h.",
        "regularite": f"{v*100:.0f} % des 26 dernières semaines comptent au moins 3 sorties.",
        "volume": f"{v:.0f} km-effort par semaine en moyenne sur 12 semaines.",
    }[k]
    return f"{base} → {_lvl(s)} ({s:.0f}/100).{t}"
