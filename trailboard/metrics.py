"""Métriques par activité, volumes hebdomadaires et charge d'entraînement."""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from .config import ATL_DAYS, CTL_DAYS, GENERIC_NAME, KM_EFFORT_DPLUS_M


def enrich(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["hours"] = df["duration_seconds"] / 3600
    df["km_effort"] = df["distance_km"] + df["elevation_gain_m"] / KM_EFFORT_DPLUS_M
    df["eq_speed_kmh"] = df["km_effort"] / df["hours"]          # vitesse équivalent plat
    df["dplus_per_km"] = df["elevation_gain_m"] / df["distance_km"]
    df["vam_mh"] = df["elevation_gain_m"] / df["hours"]
    generic = re.compile(GENERIC_NAME, re.I)
    df["is_race"] = (df["km_effort"] >= 40) & ~df["name"].fillna("").map(lambda n: bool(generic.match(n.strip())))
    return df


def weekly(df: pd.DataFrame, until: pd.Timestamp, weeks: int = 104) -> pd.DataFrame:
    d = df.copy()
    d["week"] = d["date"].dt.to_period("W-SUN").dt.start_time
    g = d.groupby("week").agg(
        sessions=("activity_id", "count"), distance_km=("distance_km", "sum"),
        dplus_m=("elevation_gain_m", "sum"), km_effort=("km_effort", "sum"), hours=("hours", "sum"),
    )
    last = until.to_period("W-SUN").start_time
    idx = pd.date_range(last - pd.Timedelta(weeks=weeks - 1), last, freq="7D")
    return g.reindex(idx, fill_value=0).rename_axis("week").reset_index()


def load_series(df: pd.DataFrame, until: pd.Timestamp) -> pd.DataFrame:
    """CTL / ATL / TSB (Banister) avec la charge = km-effort du jour."""
    if df.empty:
        return pd.DataFrame(columns=["date", "load", "ctl", "atl", "tsb"])
    days = pd.date_range(df["date"].min() - pd.Timedelta(days=1), until, freq="D")  # J-1 à 0 : CTL/ATL partent de zéro
    load = df.groupby("date")["km_effort"].sum().reindex(days, fill_value=0.0)
    ctl = load.ewm(alpha=1 - np.exp(-1 / CTL_DAYS), adjust=False).mean()
    atl = load.ewm(alpha=1 - np.exp(-1 / ATL_DAYS), adjust=False).mean()
    out = pd.DataFrame({"date": days, "load": load.values, "ctl": ctl.values, "atl": atl.values})
    # forme du jour = fitness - fatigue de la veille (avant la séance du jour)
    out["tsb"] = out["ctl"].shift(1, fill_value=0) - out["atl"].shift(1, fill_value=0)
    return out


BANDS = [10, 20, 30, 50, 80, 100]


def best_by_effort_band(df: pd.DataFrame) -> list[dict]:
    """Meilleure vitesse équivalent-plat par bande de km-effort (sorties de 90 % à 115 % de la bande)."""
    out = []
    for b in BANDS:
        sub = df[(df["km_effort"] >= 0.9 * b) & (df["km_effort"] <= 1.15 * b)]
        if sub.empty:
            continue
        r = sub.loc[sub["eq_speed_kmh"].idxmax()]
        out.append({
            "band": b, "name": r["name"], "date": r["date"].strftime("%Y-%m-%d"),
            "distance_km": round(r["distance_km"], 1), "dplus_m": round(r["elevation_gain_m"]),
            "duration_seconds": int(r["duration_seconds"]), "eq_speed_kmh": round(r["eq_speed_kmh"], 2),
        })
    return out
