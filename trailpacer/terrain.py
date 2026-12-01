"""Difficulté du terrain : heuristique GPX seule + enrichissement OSM (surface, sac_scale)."""
from __future__ import annotations

import numpy as np
import pandas as pd

# Classes de terrain, du plus roulant au plus technique
CLASSES = ["route", "roulant", "technique", "tres_technique"]


def gpx_features(c: pd.DataFrame, window_m: float = 200.0) -> pd.DataFrame:
    """Features de technicité calculées uniquement depuis la géométrie.

    - rugosité : écart-type de la pente haute-fréquence (pierriers, marches, racines se voient
      dans le profil avant lissage)
    - sinuosité : variation de cap par 100 m (lacets, single-track)
    - raideur : |pente| moyenne
    """
    step = float(c.step_m.iloc[0])
    n = max(3, int(window_m / step))
    raw_grade = np.gradient(c.ele_raw.values, c.dist_m.values)
    hf = raw_grade - pd.Series(raw_grade).rolling(n * 3, center=True, min_periods=1).mean().values
    out = c.copy()
    out["rough"] = pd.Series(hf).rolling(n, center=True, min_periods=1).std().fillna(0).values
    out["sinuo"] = c.curv_deg_100m.rolling(n, center=True, min_periods=1).mean().values
    out["steep"] = c.grade.abs().rolling(n, center=True, min_periods=1).mean().values
    return out


def tech_score(f: pd.DataFrame) -> pd.Series:
    """Score 0-1. Poids heuristiques à CALIBRER (cf. calibrate_weights dans model.py)."""
    s_steep = np.clip((f.steep - 0.08) / 0.25, 0, 1)
    s_sin = np.clip(f.sinuo / 60.0, 0, 1)
    s_rough = np.clip(f.rough / 0.06, 0, 1)
    return 0.4 * s_steep + 0.3 * s_sin + 0.3 * s_rough


def classify(score: pd.Series) -> pd.Series:
    bins = [-np.inf, 0.15, 0.40, 0.65, np.inf]
    return pd.cut(score, bins=bins, labels=CLASSES).astype(str)


# --- OSM -----------------------------------------------------------------------------

_SURFACE_TECH = {
    "asphalt": 0.0, "paved": 0.0, "concrete": 0.02, "paving_stones": 0.05,
    "compacted": 0.12, "fine_gravel": 0.12, "gravel": 0.2, "dirt": 0.3, "ground": 0.3,
    "grass": 0.3, "earth": 0.3, "sand": 0.5, "mud": 0.55, "rock": 0.8, "pebblestone": 0.7,
    "scree": 0.95,
}
_SAC = {"hiking": 0.35, "mountain_hiking": 0.55, "demanding_mountain_hiking": 0.8,
        "alpine_hiking": 0.95, "demanding_alpine_hiking": 1.0}
_HIGHWAY = {"motorway": 0.0, "primary": 0.0, "secondary": 0.0, "tertiary": 0.0,
            "residential": 0.0, "unclassified": 0.02, "service": 0.05, "track": 0.2,
            "cycleway": 0.02, "footway": 0.2, "path": 0.45, "steps": 0.6, "bridleway": 0.3}


def osm_tech_prior(tags: dict) -> float | None:
    """Convertit les tags d'un way OSM en a priori de technicité 0-1 (None si aucune info)."""
    vals = []
    if tags.get("sac_scale") in _SAC:
        vals.append(_SAC[tags["sac_scale"]])
    if tags.get("surface") in _SURFACE_TECH:
        vals.append(_SURFACE_TECH[tags["surface"]])
    if tags.get("highway") in _HIGHWAY:
        vals.append(_HIGHWAY[tags["highway"]])
    if "mtb:scale" in tags:
        try:
            vals.append(min(1.0, 0.3 + 0.15 * int(tags["mtb:scale"])))
        except ValueError:
            pass
    if tags.get("trail_visibility") in ("bad", "horrible", "no"):
        vals.append(0.85)
    return float(max(vals)) if vals else None


def fetch_osm_ways(lat_min, lon_min, lat_max, lon_max, timeout=60):
    """Récupère les ways routables via Overpass. Nécessite l'accès réseau à overpass-api.de."""
    import requests

    q = f"""[out:json][timeout:{timeout}];
    way["highway"]({lat_min},{lon_min},{lat_max},{lon_max});
    out tags geom;"""
    r = requests.post("https://overpass-api.de/api/interpreter", data={"data": q}, timeout=timeout + 10)
    r.raise_for_status()
    return r.json()["elements"]


def assign_osm(c: pd.DataFrame, ways: list[dict], max_dist_m: float = 25.0) -> pd.Series:
    """Prior OSM pour chaque point du parcours (NaN si aucun way à moins de `max_dist_m`)."""
    from scipy.spatial import cKDTree

    pts, prior = [], []
    for w in ways:
        p = osm_tech_prior(w.get("tags", {}))
        if p is None:
            continue
        for g in w.get("geometry", []):
            pts.append((g["lat"] * 111_320.0, g["lon"] * 111_320.0 * np.cos(np.radians(g["lat"]))))
            prior.append(p)
    if not pts:
        return pd.Series(np.nan, index=c.index)
    tree = cKDTree(np.array(pts))
    q = np.c_[c.lat * 111_320.0, c.lon * 111_320.0 * np.cos(np.radians(c.lat))]
    dist, idx = tree.query(q)
    prior = np.array(prior)
    return pd.Series(np.where(dist <= max_dist_m, prior[idx], np.nan), index=c.index)


def combine(geo_score: pd.Series, osm_prior: pd.Series | None, w_osm: float = 0.6) -> pd.Series:
    """Fusionne géométrie et OSM ; sans OSM on garde le score géométrique."""
    if osm_prior is None:
        return geo_score
    return pd.Series(np.where(osm_prior.notna(), w_osm * osm_prior + (1 - w_osm) * geo_score, geo_score), index=geo_score.index)
