"""Télécharge les streams seconde par seconde de tes activités Strava (data/streams/<id>.csv).

Réutilise les variables d'environnement de extract_strava.py (STRAVA_ACCESS_TOKEN).
Usage : python extract_streams.py --min-km 15 --limit 50
"""
import argparse
import os
import time

import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv(override=True)
HDR = {"Authorization": f"Bearer {os.getenv('STRAVA_ACCESS_TOKEN')}"}
KEYS = "time,distance,altitude,velocity_smooth,grade_smooth,heartrate,cadence,temp,latlng,moving"


def fetch_stream(activity_id: int) -> pd.DataFrame:
    r = requests.get(
        f"https://www.strava.com/api/v3/activities/{activity_id}/streams",
        headers=HDR, params={"keys": KEYS, "key_by_type": "true"}, timeout=30,
    )
    r.raise_for_status()
    s = r.json()
    df = pd.DataFrame({k: v["data"] for k, v in s.items() if k != "latlng"})
    if "latlng" in s:
        df[["lat", "lon"]] = pd.DataFrame(s["latlng"]["data"], index=df.index)
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-km", type=float, default=15)
    ap.add_argument("--limit", type=int, default=50)
    a = ap.parse_args()
    acts = pd.read_csv(os.path.join(os.path.dirname(__file__), "seeds", "strava_activities.csv"))
    acts = acts[acts.distance_km >= a.min_km].sort_values("distance_km", ascending=False).head(a.limit)
    out = os.path.join(os.path.dirname(__file__), "data", "streams")
    os.makedirs(out, exist_ok=True)
    for aid in acts.activity_id:
        path = os.path.join(out, f"{aid}.csv")
        if os.path.exists(path):
            continue
        fetch_stream(aid).to_csv(path, index=False)
        print("ok", aid)
        time.sleep(1.5)  # limite Strava : 100 req / 15 min


if __name__ == "__main__":
    main()
