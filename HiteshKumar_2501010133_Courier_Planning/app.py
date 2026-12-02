"""Web version of the Intelligent Courier Planning System.

Runs a small local web server (Python standard library only) that serves an
interactive dashboard and runs the real planner from src/ on every request.

Author : Hitesh Kumar  |  Roll No: 2501010133
Usage  : python app.py            -> opens http://127.0.0.1:8000
         python app.py --port 8080 --no-browser

API
  GET  /api/datasets           summary of the sample datasets in data/
  POST /api/plan               run the full pipeline (JSON body, see plan())
  GET  /api/benchmark          saved results from output/benchmark_results.csv
  POST /api/benchmark          re-run the benchmark live (quick sizes)
"""

import argparse
import contextlib
import csv
import io
import json
import os
import re
import shutil
import tempfile
import threading
import time
import webbrowser
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

import main as cli                                   # reuse the console trace printer
from src.datagen import generate_graph, generate_parcels
from src.models import load_graph_json, load_parcels
from src.tsp import expand_route

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
STATIC = os.path.join(ROOT, "static")
DATASETS = ("small", "medium", "large")
MAX_PARCELS, MAX_CAPACITY, MAX_NODES = 1000, 2000, 300
BENCH_LOCK = threading.Lock()


def _paths(name):
    return (os.path.join(DATA, f"{name}_parcels.csv"), os.path.join(DATA, f"{name}_graph.json"))


def dataset_summary():
    out = []
    for name in DATASETS:
        pp, gp = _paths(name)
        g = load_graph_json(gp)
        out.append(dict(name=name, parcels=len(load_parcels(pp)), nodes=len(g["nodes"]),
                        roads=len(g["edges"]), capacity=g["vehicle_capacity"]))
    return out


def _int(v, lo, hi, field):
    try:
        v = int(v)
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be a whole number")
    if not lo <= v <= hi:
        raise ValueError(f"{field} must be between {lo} and {hi}")
    return v


def build_input(req):
    """Return (parcel rows, graph dict, label) for the request."""
    rnd = req.get("random")
    if rnd:
        n = _int(rnd.get("parcels", 40), 1, MAX_PARCELS, "Random parcels")
        nodes = _int(rnd.get("nodes", 20), 3, MAX_NODES, "Random locations")
        seed = _int(rnd.get("seed", 1), 0, 10**9, "Seed")
        graph = generate_graph(nodes, seed=seed)
        graph["vehicle_capacity"] = 2 * n
        rows = generate_parcels(n, graph, seed=seed)
        label = f"random (seed {seed})"
    else:
        name = req.get("dataset", "small")
        if name not in DATASETS:
            raise ValueError("Unknown dataset")
        pp, gp = _paths(name)
        graph = load_graph_json(gp)
        rows = [p.__dict__.copy() for p in load_parcels(pp)]
        label = name
    nodes = set(graph["nodes"]) - {graph["depot"]}
    for x in req.get("extra_parcels", []) or []:
        pid = str(x.get("parcel_id", "")).strip()[:12] or f"X{len(rows) + 1}"
        dest = str(x.get("destination", "")).strip()
        if dest not in nodes:
            raise ValueError(f"Destination {dest or '(blank)'} is not a customer node on this map")
        rows.append(dict(parcel_id=pid, destination=dest,
                         weight=_int(x.get("weight"), 1, 100, "Weight"),
                         priority=_int(x.get("priority"), 1, 5, "Priority"),
                         deadline=_int(x.get("deadline"), 1, 168, "Deadline")))
    if len(rows) > MAX_PARCELS:
        raise ValueError(f"At most {MAX_PARCELS} parcels")
    if req.get("capacity") not in (None, ""):
        graph["vehicle_capacity"] = _int(req["capacity"], 1, MAX_CAPACITY, "Capacity")
    return rows, graph, label


def plan(req):
    rows, graph, label = build_input(req)
    two = bool(req.get("two_opt", True))
    tmp = tempfile.mkdtemp(prefix="courier_")
    try:
        pp, gp = os.path.join(tmp, "parcels.csv"), os.path.join(tmp, "graph.json")
        with open(pp, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["parcel_id", "destination", "weight", "priority", "deadline"])
            w.writeheader()
            w.writerows(rows)
        with open(gp, "w") as f:
            json.dump(graph, f)
        buf = io.StringIO()
        t0 = time.perf_counter()
        with contextlib.redirect_stdout(buf):       # same trace as `python main.py`
            r = cli.main(["--parcels", pp, "--graph", gp] + (["--two-opt"] if two else []))
        total = (time.perf_counter() - t0) * 1000
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    trace = re.sub(r"(Parcels file : )\S+", rf"\g<1>{label} parcels", buf.getvalue())
    trace = re.sub(r"(Graph file   : )\S+", rf"\g<1>{label} graph", trace)
    chosen = {p.parcel_id for p in r.chosen}
    gch = {p.parcel_id for p in r.greedy_chosen}
    cap = graph["vehicle_capacity"]

    def legs(tour):
        return [[a, b, r.dist_matrix[a][b], r.path_matrix[a][b]] for a, b in zip(tour, tour[1:])]

    res = dict(
        label=label, depot=graph["depot"], capacity=cap, coords=graph["coords"], edges=graph["edges"],
        parcels=[[p.parcel_id, p.destination, p.weight, p.priority, p.deadline, p.score(),
                  int(p.parcel_id in chosen), int(p.parcel_id in gch)] for p in r.sorted_parcels],
        best=r.best_score, greedy=r.greedy_score, load=sum(p.weight for p in r.chosen),
        stops=r.stops, tour=r.tour, nn_km=r.route_length, legs=legs(r.tour), full=r.full_route,
        tour2=r.tour_2opt, two_km=r.length_2opt,
        legs2=legs(r.tour_2opt) if r.tour_2opt else None,
        full2=expand_route(r.tour_2opt, r.path_matrix) if r.tour_2opt else None,
        opt_km=r.optimal_length, opt_tour=r.optimal_tour,
        timings={k: round(v * 1000, 4) for k, v in r.timings.items()}, total_ms=round(total, 2),
        trace=trace)
    if len(r.dp) * len(r.dp[0]) <= 2500:
        res["dp"] = r.dp
    if len(r.stops) <= 14:
        res["matrix"] = [[r.dist_matrix[a][b] for b in r.stops] for a in r.stops]
    return res


def saved_benchmark():
    path = os.path.join(ROOT, "output", "benchmark_results.csv")
    if not os.path.exists(path):
        return []
    with open(path, newline="") as f:
        return [{k: float(v) for k, v in row.items()} for row in csv.DictReader(f)]


def live_benchmark():
    import benchmark                                 # imported here: only needed on demand
    with BENCH_LOCK, contextlib.redirect_stdout(io.StringIO()):
        rows = benchmark.run([10, 50, 100, 250, 500])
    return [{k: round(v, 4) if isinstance(v, float) else v for k, v in row.items()} for row in rows]


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=STATIC, **kw)

    def log_message(self, fmt, *args):              # keep the console readable
        if "/api/" in (self.path or ""):
            print(f"  {self.command} {self.path}")

    def _json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/datasets":
            return self._json(dataset_summary())
        if self.path == "/api/benchmark":
            return self._json(saved_benchmark())
        return super().do_GET()

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            req = json.loads(self.rfile.read(n) or b"{}") if n else {}
            if self.path == "/api/plan":
                return self._json(plan(req))
            if self.path == "/api/benchmark":
                return self._json(live_benchmark())
            return self._json({"error": "Unknown endpoint"}, 404)
        except ValueError as e:
            return self._json({"error": str(e)}, 400)
        except Exception as e:                       # show the reason in the page
            return self._json({"error": f"{type(e).__name__}: {e}"}, 500)


def run_server():
    ap = argparse.ArgumentParser(description="Courier planning web dashboard")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{args.port}"
    print("=" * 64)
    print("  INTELLIGENT COURIER PLANNING SYSTEM - web dashboard")
    print("  Hitesh Kumar | Roll No 2501010133 | DAA Capstone")
    print(f"  Open {url} in your browser.  Press Ctrl+C to stop.")
    print("=" * 64)
    if not args.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
