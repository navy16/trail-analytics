"""Chargement des activités : Strava (CSV seed) et RunMotion Coach (CSV / GPX / TCX)."""
from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

import pandas as pd

COLUMNS = [
    "activity_id", "source", "name", "type", "date", "start_time", "distance_km",
    "duration_seconds", "elevation_gain_m", "average_speed_kmh", "max_speed_kmh",
    "avg_hr",
]

# Alias d'en-têtes (FR / EN) acceptés pour un export CSV RunMotion Coach ou générique.
ALIASES = {
    "name": ["name", "nom", "titre", "title", "activity", "activité"],
    "date": ["date", "start_time", "start", "début", "debut", "datetime"],
    "distance_km": ["distance_km", "distance", "distance (km)", "dist_km"],
    "duration_seconds": ["duration_seconds", "duration", "durée", "duree", "temps", "moving_time", "time"],
    "elevation_gain_m": ["elevation_gain_m", "d+", "dplus", "dénivelé positif", "denivele", "elevation", "ascent", "elevation_gain"],
    "avg_hr": ["avg_hr", "fc moyenne", "fc_moy", "average_heartrate", "avg heart rate"],
    "type": ["type", "sport"],
}


def _parse_duration(v) -> float | None:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    m = re.fullmatch(r"(?:(\d+):)?(\d{1,2}):(\d{2})", s)
    if m:
        h, mi, se = (int(x) if x else 0 for x in m.groups())
        return h * 3600 + mi * 60 + se
    try:
        return float(s.replace(",", "."))
    except ValueError:
        return None


def _finalize(df: pd.DataFrame, source: str) -> pd.DataFrame:
    df = df.copy()
    df["source"] = source
    for c in COLUMNS:
        if c not in df:
            df[c] = None
    df["start_time"] = pd.to_datetime(df["start_time"], errors="coerce", utc=True).dt.tz_localize(None)
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.normalize()
    df["date"] = df["date"].fillna(df["start_time"].dt.normalize())
    for c in ["distance_km", "duration_seconds", "elevation_gain_m", "average_speed_kmh", "max_speed_kmh", "avg_hr"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["elevation_gain_m"] = df["elevation_gain_m"].fillna(0.0)
    miss = df["average_speed_kmh"].isna() & (df["duration_seconds"] > 0)
    df.loc[miss, "average_speed_kmh"] = df.loc[miss, "distance_km"] / (df.loc[miss, "duration_seconds"] / 3600)
    df = df[(df["distance_km"] > 0) & (df["duration_seconds"] > 0) & df["date"].notna()]
    return df[COLUMNS].reset_index(drop=True)


def load_strava(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["activity_id"] = df["activity_id"].astype(str)
    df = df[df["type"].isin(["Run", "TrailRun"])]
    return _finalize(df, "strava")


def load_runmotion_csv(path: Path) -> pd.DataFrame:
    raw = pd.read_csv(path, sep=None, engine="python")
    lower = {c.strip().lower(): c for c in raw.columns}
    out = pd.DataFrame()
    for target, names in ALIASES.items():
        for n in names:
            if n in lower:
                out[target] = raw[lower[n]]
                break
    if "date" not in out or "distance_km" not in out:
        raise ValueError(f"{path}: colonnes date/distance introuvables ({list(raw.columns)})")
    out["start_time"] = out["date"]
    if "duration_seconds" in out:
        out["duration_seconds"] = out["duration_seconds"].map(_parse_duration)
    if "distance_km" in out:  # "12,5" -> 12.5
        out["distance_km"] = out["distance_km"].astype(str).str.replace(",", ".").str.extract(r"([\d.]+)")[0]
    out["activity_id"] = [f"rm-{path.stem}-{i}" for i in range(len(out))]
    if "type" in out:
        out = out[~out["type"].astype(str).str.lower().str.contains("bike|vélo|velo|ride|swim|natation", regex=True)]
    out["type"] = "Run"
    return _finalize(out, "runmotion")


def _haversine(lat1, lon1, lat2, lon2) -> float:
    p = math.pi / 180
    a = math.sin((lat2 - lat1) * p / 2) ** 2 + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2
    return 12742000 * math.asin(math.sqrt(a))


def _summarise_points(pts: list[tuple[datetime, float, float, float | None]]) -> dict | None:
    if len(pts) < 2:
        return None
    dist = gain = 0.0
    prev_ele = pts[0][3]
    for a, b in zip(pts, pts[1:]):
        dist += _haversine(a[1], a[2], b[1], b[2])
        if b[3] is not None and prev_ele is not None:
            d = b[3] - prev_ele
            if abs(d) >= 3:  # hystérésis : ignore le bruit GPS < 3 m
                gain += max(d, 0)
                prev_ele = b[3]
        elif b[3] is not None:
            prev_ele = b[3]
    secs = (pts[-1][0] - pts[0][0]).total_seconds()
    return {"start_time": pts[0][0], "distance_km": dist / 1000, "duration_seconds": secs, "elevation_gain_m": gain}


def _iso(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).replace(tzinfo=None)


def load_track_file(path: Path) -> dict | None:
    """Résume un fichier GPX ou TCX (distance, durée, D+)."""
    tree = ET.parse(path)
    pts = []
    for el in tree.iter():
        tag = el.tag.split("}")[-1]
        if tag == "trkpt":
            t = ele = None
            for ch in el:
                ct = ch.tag.split("}")[-1]
                if ct == "time":
                    t = _iso(ch.text.strip())
                elif ct == "ele":
                    ele = float(ch.text)
            if t:
                pts.append((t, float(el.get("lat")), float(el.get("lon")), ele))
        elif tag == "Trackpoint":
            d = {c.tag.split("}")[-1]: c for c in el}
            pos = d.get("Position")
            if pos is not None and "Time" in d:
                p = {c.tag.split("}")[-1]: c.text for c in pos}
                ele = d.get("AltitudeMeters")
                pts.append((_iso(d["Time"].text.strip()), float(p["LatitudeDegrees"]), float(p["LongitudeDegrees"]),
                            float(ele.text) if ele is not None else None))
    return _summarise_points(pts)


def load_runmotion_dir(folder: Path) -> pd.DataFrame:
    frames = []
    for f in sorted(folder.glob("*.csv")):
        frames.append(load_runmotion_csv(f))
    rows = []
    for f in sorted(list(folder.glob("*.gpx")) + list(folder.glob("*.tcx"))):
        s = load_track_file(f)
        if s:
            rows.append({**s, "name": f.stem, "type": "Run", "activity_id": f"rm-{f.stem}", "date": s["start_time"]})
    if rows:
        frames.append(_finalize(pd.DataFrame(rows), "runmotion"))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=COLUMNS)


def merge_sources(strava: pd.DataFrame, runmotion: pd.DataFrame) -> pd.DataFrame:
    """Fusionne en dédoublonnant : RunMotion synchronise souvent vers Strava.
    Doublon = même jour et distance à +-5 % ; Strava est conservé."""
    if runmotion.empty:
        return strava.sort_values("date").reset_index(drop=True)
    keep = []
    for _, r in runmotion.iterrows():
        same_day = strava[strava["date"] == r["date"]]
        dup = ((same_day["distance_km"] - r["distance_km"]).abs() <= 0.05 * r["distance_km"]).any()
        keep.append(not dup)
    merged = pd.concat([strava, runmotion[keep]], ignore_index=True)
    return merged.sort_values("date").reset_index(drop=True)
