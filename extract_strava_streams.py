"""Mesure ta vitesse par classe de pente (montée / plat / descente) depuis les flux Strava.

Alimente la dimension « Descente » du profil et le facteur descente du planificateur.
Limite Strava ~100 requêtes / 15 min : le script est incrémental, relance-le jusqu'à épuisement.

    python extract_strava_streams.py --limit 80
"""
import argparse
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from dotenv import load_dotenv

from trailboard.profile import GRADE_EDGES

OUT = Path(__file__).parent / "imports" / "strava_grade_profile.csv"


def grade_bins(distance, altitude, time_s, window_m=50):
    """Découpe un flux en classes de pente. Retourne un DataFrame (grade_bin, dist_m, time_s)."""
    d, z, t = map(np.asarray, (distance, altitude, time_s))
    # lissage de l'altitude (bruit GPS/baro) puis pente sur fenêtres de ~50 m
    z = pd.Series(z).rolling(5, center=True, min_periods=1).mean().to_numpy()
    idx = np.searchsorted(d, np.arange(0, d[-1], window_m))
    idx = np.unique(np.append(idx, len(d) - 1))
    dd, dz, dt = np.diff(d[idx]), np.diff(z[idx]), np.diff(t[idx])
    ok = (dd > 10) & (dt > 0) & (dd / np.maximum(dt, 1) < 8)  # ignore pauses et sauts GPS
    g = 100 * dz[ok] / dd[ok]
    b = np.digitize(g, GRADE_EDGES)
    df = pd.DataFrame({"grade_bin": b, "dist_m": dd[ok], "time_s": dt[ok]})
    return df.groupby("grade_bin", as_index=False).sum()


def main():
    load_dotenv(override=True)
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=80, help="nb max d'activités à traiter")
    args = ap.parse_args()
    headers = {"Authorization": f"Bearer {os.getenv('STRAVA_ACCESS_TOKEN')}"}
    acts = pd.read_csv(Path(__file__).parent / "seeds" / "strava_activities.csv")
    acts = acts[acts["distance_km"] >= 5].sort_values("date", ascending=False)
    done = pd.read_csv(OUT) if OUT.exists() else pd.DataFrame(columns=["activity_id", "grade_bin", "dist_m", "time_s"])
    todo = acts[~acts["activity_id"].isin(done["activity_id"])].head(args.limit)
    frames = [done]
    for n, aid in enumerate(todo["activity_id"], 1):
        r = requests.get(f"https://www.strava.com/api/v3/activities/{aid}/streams", headers=headers,
                         params={"keys": "time,distance,altitude", "key_by_type": "true"})
        if r.status_code == 429:
            print("Limite de requêtes atteinte : relance dans 15 min."); break
        if r.status_code != 200:
            print(f"{aid}: {r.status_code}"); continue
        s = r.json()
        if not all(k in s for k in ("time", "distance", "altitude")):
            continue
        g = grade_bins(s["distance"]["data"], s["altitude"]["data"], s["time"]["data"])
        g.insert(0, "activity_id", aid)
        frames.append(g)
        print(f"[{n}/{len(todo)}] {aid}")
        time.sleep(0.3)
    OUT.parent.mkdir(exist_ok=True)
    pd.concat(frames).to_csv(OUT, index=False)
    print(f"💾 {OUT}")


if __name__ == "__main__":
    main()
