import argparse
import functools
import http.server
import socketserver

from . import build

ap = argparse.ArgumentParser(prog="python -m trailboard")
sub = ap.add_subparsers(dest="cmd", required=True)
b = sub.add_parser("build", help="génère web/data/dashboard.js")
b.add_argument("--as-of", help="date de référence YYYY-MM-DD (défaut : aujourd'hui)")
s = sub.add_parser("serve", help="build puis sert le dashboard sur http://localhost:8000")
s.add_argument("--port", type=int, default=8000)
s.add_argument("--as-of")
args = ap.parse_args()

out = build.write(build.build(args.as_of))
print(f"✅ {out}")
if args.cmd == "serve":
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(build.ROOT / "web"))
    with socketserver.TCPServer(("", args.port), handler) as srv:
        print(f"🏔  http://localhost:{args.port}")
        srv.serve_forever()
