import argparse
from datetime import datetime

from . import gpx, terrain
from .model import PersonalModel
from .planner import fmt_hms, km_splits, plan


def pace(txt: str) -> float:
    m, s = txt.split(":")
    return 1000.0 / (int(m) * 60 + int(s))


def main():
    ap = argparse.ArgumentParser(prog="trailpacer")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan", help="Temps de passage prévus pour un GPX")
    p.add_argument("gpx")
    p.add_argument("--start", required=True, help="ISO avec fuseau, ex. 2026-10-02T17:30:00+02:00")
    p.add_argument("--flat-pace", default="5:30", help="allure plat frais, mm:ss/km")
    p.add_argument("--vam", type=float, default=800)
    p.add_argument("--temp", type=float, default=None, help="température constante (°C)")
    p.add_argument("--out", default=None, help="CSV des splits au km")
    a = ap.parse_args()

    c = gpx.resample(gpx.read_gpx(a.gpx))
    f = terrain.gpx_features(c)
    score = terrain.tech_score(f)
    model = PersonalModel(flat_speed=pace(a.flat_pace), vam=a.vam)
    res = plan(c, score.values, model, datetime.fromisoformat(a.start), temp_c=a.temp)
    d_plus, d_moins = gpx.elevation_gain(c.ele.values)
    print(f"Distance {c.dist_m.iloc[-1]/1000:.1f} km | D+ {d_plus:.0f} m | D- {d_moins:.0f} m")
    print(f"Temps estimé {fmt_hms(res.elapsed_s.iloc[-1])} | nuit {res.is_night.mean():.0%} du parcours")
    print("Terrain :", terrain.classify(score).value_counts(normalize=True).round(2).to_dict())
    sp = km_splits(res)
    if a.out:
        sp.to_csv(a.out)
    print(sp.head(10).to_string())


main()
