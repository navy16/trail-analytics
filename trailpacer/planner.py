"""Plan de course : temps de passage par segment avec fatigue, nuit et météo."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from .model import PersonalModel


def sun_elevation(lat: float, lon: float, when_utc: datetime) -> float:
    """Hauteur du soleil en degrés (approximation NOAA, ±0.5°, suffisante pour jour/nuit)."""
    when_utc = when_utc.astimezone(timezone.utc)
    doy = when_utc.timetuple().tm_yday
    hour = when_utc.hour + when_utc.minute / 60 + when_utc.second / 3600
    g = 2 * np.pi / 365 * (doy - 1 + (hour - 12) / 24)
    eqt = 229.18 * (0.000075 + 0.001868 * np.cos(g) - 0.032077 * np.sin(g)
                    - 0.014615 * np.cos(2 * g) - 0.040849 * np.sin(2 * g))
    decl = (0.006918 - 0.399912 * np.cos(g) + 0.070257 * np.sin(g)
            - 0.006758 * np.cos(2 * g) + 0.000907 * np.sin(2 * g)
            - 0.002697 * np.cos(3 * g) + 0.00148 * np.sin(3 * g))
    tst = (hour * 60 + eqt + 4 * lon) % 1440
    ha = np.radians(tst / 4 - 180)
    la = np.radians(lat)
    cosz = np.sin(la) * np.sin(decl) + np.cos(la) * np.cos(decl) * np.cos(ha)
    return float(90 - np.degrees(np.arccos(np.clip(cosz, -1, 1))))


def plan(
    course: pd.DataFrame,
    tech: np.ndarray,
    model: PersonalModel,
    start: datetime,
    temp_c=None,
    night_below_deg: float = -6.0,
    stops: dict[float, float] | None = None,
) -> pd.DataFrame:
    """Simule la course segment par segment.

    course : sortie de gpx.resample ; tech : score 0-1 par segment ; start : datetime avec fuseau.
    temp_c : None, float, ou array (une valeur par segment) — ex. issu d'une prévision.
    stops  : {km: secondes d'arrêt} (ravitos).
    """
    n = len(course)
    step = course.step_m.values
    v_base = model.base_speed(course.grade.values, np.asarray(tech))
    temps = np.full(n, np.nan) if temp_c is None else np.broadcast_to(np.asarray(temp_c, float), (n,))
    stops = dict(sorted((stops or {}).items()))
    stop_keys = list(stops)
    t = 0.0
    out_t, out_v, out_night, out_clock = np.empty(n), np.empty(n), np.empty(n, bool), []
    next_stop = 0
    for i in range(n):
        now = start + timedelta(seconds=t)
        night = sun_elevation(course.lat.values[i], course.lon.values[i], now) < night_below_deg
        temp = None if np.isnan(temps[i]) else float(temps[i])
        v = (v_base[i] * model.fatigue_mult(t) * model.night_mult(night, tech[i])
             * model.weather_mult(temp))
        t += step[i] / max(v, 0.15)
        while next_stop < len(stop_keys) and course.dist_m.values[i] >= stop_keys[next_stop] * 1000:
            t += stops[stop_keys[next_stop]]
            next_stop += 1
        out_t[i], out_v[i], out_night[i] = t, v, night
        out_clock.append(start + timedelta(seconds=t))
    res = course.copy()
    res["tech"] = tech
    res["speed_ms"] = out_v
    res["pace_s_km"] = 1000.0 / out_v
    res["elapsed_s"] = out_t
    res["is_night"] = out_night
    res["clock"] = out_clock
    return res


def km_splits(res: pd.DataFrame) -> pd.DataFrame:
    g = res.assign(km=(res.dist_m // 1000).astype(int)).groupby("km")
    sp = pd.DataFrame({
        "d_plus": g.apply(lambda x: x.ele.diff().clip(lower=0).sum(), include_groups=False),
        "d_moins": g.apply(lambda x: (-x.ele.diff().clip(upper=0)).sum(), include_groups=False),
        "tech": g.tech.mean(),
        "night_share": g.is_night.mean(),
        "elapsed_end_s": g.elapsed_s.max(),
    })
    sp["split_s"] = sp.elapsed_end_s.diff().fillna(sp.elapsed_end_s)
    return sp.round(2)


def fmt_hms(s: float) -> str:
    s = int(round(s))
    return f"{s // 3600}h{(s % 3600) // 60:02d}'{s % 60:02d}\""
