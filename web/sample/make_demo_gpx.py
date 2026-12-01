"""Génère web/sample/demo-50k.gpx : parcours synthétique de ~50 km / ~2 800 m D+ avec 3 ravitos."""
import math

pts, lat, lon = [], 45.0, 6.0
dist = 0.0
while dist < 50000:
    x = dist / 50000
    ele = 900 + 450 * math.sin(x * math.pi * 6) * (0.6 + 0.4 * math.sin(x * 9)) + 110 * math.sin(x * 40)
    pts.append((lat, lon, ele))
    step = 100
    heading = 0.6 + 0.8 * math.sin(x * 12)          # cap sinueux
    lat += step * math.cos(heading) / 111320
    lon += step * math.sin(heading) / (111320 * math.cos(lat * math.pi / 180))
    dist += step
wp = [(12, "Ravito Col"), (27, "Ravito Lac"), (39, "Ravito Refuge")]
out = ['<?xml version="1.0"?><gpx version="1.1" creator="trailboard"><trk><name>Démo 50K</name><trkseg>']
out += [f'<trkpt lat="{a:.6f}" lon="{b:.6f}"><ele>{e:.1f}</ele></trkpt>' for a, b, e in pts]
out.append("</trkseg></trk>")
for km, name in wp:
    a, b, _ = pts[int(km * 10)]
    out.append(f'<wpt lat="{a:.6f}" lon="{b:.6f}"><name>{name}</name></wpt>')
out.append("</gpx>")
open(__file__.replace("make_demo_gpx.py", "demo-50k.gpx"), "w", encoding="utf-8").write("\n".join(out))
