"""Lecture GPX, rééchantillonnage régulier, pente et courbure."""
from __future__ import annotations

import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd

R_EARTH = 6_371_000.0


def haversine(lat1, lon1, lat2, lon2):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi = p2 - p1
    dlmb = np.radians(lon2) - np.radians(lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dlmb / 2) ** 2
    return 2 * R_EARTH * np.arcsin(np.sqrt(a))


def read_gpx(path: str) -> pd.DataFrame:
    """Retourne lat, lon, ele (m) pour chaque trkpt/rtept, sans dépendance externe."""
    rows = []
    for _, el in ET.iterparse(path):
        tag = el.tag.rsplit("}", 1)[-1]
        if tag in ("trkpt", "rtept"):
            ele = None
            for child in el:
                if child.tag.rsplit("}", 1)[-1] == "ele":
                    ele = float(child.text)
            rows.append((float(el.attrib["lat"]), float(el.attrib["lon"]), ele))
            el.clear()
    df = pd.DataFrame(rows, columns=["lat", "lon", "ele"])
    if df.empty:
        raise ValueError("Aucun point trouvé dans le GPX")
    df["ele"] = df["ele"].interpolate().bfill().ffill()
    return df


def resample(df: pd.DataFrame, step: float = 20.0, smooth_m: float = 100.0) -> pd.DataFrame:
    """Grille régulière tous les `step` mètres, altitude lissée, pente et courbure.

    Le lissage est indispensable : l'altitude brute d'un GPX gonfle le D+ de 10-30 %.
    """
    seg = haversine(df.lat.values[:-1], df.lon.values[:-1], df.lat.values[1:], df.lon.values[1:])
    d = np.concatenate([[0.0], np.cumsum(seg)])
    keep = np.concatenate([[True], seg > 0.5])  # supprime les points quasi-dupliqués
    d, lat, lon, ele = d[keep], df.lat.values[keep], df.lon.values[keep], df.ele.values[keep]
    grid = np.arange(0.0, d[-1], step)
    out = pd.DataFrame(
        {
            "dist_m": grid,
            "lat": np.interp(grid, d, lat),
            "lon": np.interp(grid, d, lon),
            "ele_raw": np.interp(grid, d, ele),
        }
    )
    win = max(3, int(round(smooth_m / step)) | 1)  # fenêtre impaire
    out["ele"] = out.ele_raw.rolling(win, center=True, min_periods=1).mean()
    dz = np.gradient(out.ele.values, grid)
    out["grade"] = pd.Series(dz).rolling(3, center=True, min_periods=1).mean().values  # fraction

    # cap puis variation de cap (°/100 m) — proxy de sinuosité du sentier
    dy = np.gradient(out.lat.values) * 111_320.0
    dx = np.gradient(out.lon.values) * 111_320.0 * np.cos(np.radians(out.lat.values))
    heading = np.unwrap(np.arctan2(dx, dy))
    dh = np.abs(np.degrees(np.gradient(heading)))
    per100 = int(round(100 / step))
    out["curv_deg_100m"] = pd.Series(dh).rolling(per100, center=True, min_periods=1).sum().values
    out["step_m"] = step
    return out


def elevation_gain(ele: np.ndarray, hysteresis: float = 3.0) -> tuple[float, float]:
    """D+ / D- avec seuil d'hystérésis (ignore les variations < `hysteresis` m)."""
    gain = loss = 0.0
    ref = ele[0]
    for z in ele[1:]:
        if z - ref >= hysteresis:
            gain += z - ref
            ref = z
        elif ref - z >= hysteresis:
            loss += ref - z
            ref = z
    return gain, loss
