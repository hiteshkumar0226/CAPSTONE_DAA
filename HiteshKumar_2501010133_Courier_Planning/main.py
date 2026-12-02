"""Intelligent Courier Planning System - command line entry point.

Author : Hitesh Kumar   |   Roll No: 2501010133

Usage:
    python main.py                      # small sample dataset
    python main.py --dataset medium     # medium / large sample dataset
    python main.py --parcels my.csv --graph my.json
    python main.py --dataset small --two-opt
"""

import argparse
import os
import sys

from src.models import load_parcels, load_graph_json
from src.planner import plan_trip
from src.knapsack import format_dp_table

ROOT = os.path.dirname(os.path.abspath(__file__))


def seq(nodes, limit=None):
    """Join a node sequence with arrows, cutting the middle if it is long."""
    if limit is None or len(nodes) <= limit:
        return " -> ".join(nodes)
    half = limit // 2
    return " -> ".join(nodes[:half]) + f" -> ... ({len(nodes) - 2 * half} more) ... -> " + " -> ".join(nodes[-half:])


def banner(title):
    print()
    print("=" * 72)
    print(f" {title}")
    print("=" * 72)


def parcel_table(parcels, limit=None):
    print(f"{'#':>3}  {'Parcel':<7}{'Dest':<6}{'Wt(kg)':>7}{'Prio':>6}{'Deadline(h)':>13}{'Score':>7}")
    shown = parcels if limit is None else parcels[:limit]
    for i, p in enumerate(shown, 1):
        print(f"{i:>3}  {p.parcel_id:<7}{p.destination:<6}{p.weight:>7}{p.priority:>6}{p.deadline:>13}{p.score():>7}")
    if limit is not None and len(parcels) > limit:
        print(f"  ... ({len(parcels) - limit} more)")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Courier planning: sort + knapsack + Dijkstra + NN-TSP")
    ap.add_argument("--dataset", default="small", help="small | medium | large (files in data/)")
    ap.add_argument("--parcels", help="custom parcels CSV")
    ap.add_argument("--graph", help="custom graph JSON")
    ap.add_argument("--two-opt", action="store_true", help="also run 2-opt route improvement")
    args = ap.parse_args(argv)

    parcels_path = args.parcels or os.path.join(ROOT, "data", f"{args.dataset}_parcels.csv")
    graph_path = args.graph or os.path.join(ROOT, "data", f"{args.dataset}_graph.json")
    parcels = load_parcels(parcels_path)
    graph_data = load_graph_json(graph_path)
    cap = graph_data["vehicle_capacity"]
    big = len(parcels) > 15

    print("INTELLIGENT COURIER PLANNING SYSTEM")
    print("Hitesh Kumar | Roll No 2501010133 | DAA Capstone")
    print(f"Parcels file : {os.path.relpath(parcels_path, ROOT)}  ({len(parcels)} parcels)")
    print(f"Graph file   : {os.path.relpath(graph_path, ROOT)}  ({len(graph_data['nodes'])} nodes, "
          f"{len(graph_data['edges'])} roads)")
    print(f"Vehicle capacity: {cap} kg   Depot: {graph_data['depot']}")

    r = plan_trip(parcels, graph_data, use_two_opt=args.two_opt)

    banner("PHASE 2a: PARCEL PRIORITISATION (merge sort, key = deadline asc, priority desc)")
    parcel_table(r.sorted_parcels, limit=15 if big else None)

    banner(f"PHASE 2b: 0/1 KNAPSACK DP (capacity {cap} kg)")
    if len(r.sorted_parcels) <= 15 and cap <= 30:
        print("DP table  dp[i][w] = best score using first i parcels with capacity w\n")
        print(format_dp_table(r.dp, r.sorted_parcels, cap))
        print()
    else:
        print(f"DP table size: {len(r.dp)} rows x {len(r.dp[0])} columns "
              f"= {len(r.dp) * len(r.dp[0]):,} cells (too big to print)")
        print(f"Last row, last 8 cells: {r.dp[-1][-8:]}\n")
    used = sum(p.weight for p in r.chosen)
    print(f"Selected {len(r.chosen)} parcels  |  load {used}/{cap} kg  |  total score {r.best_score}")
    print("Packing plan (in priority order):")
    parcel_table(r.chosen, limit=15 if big else None)
    print(f"\nDeferred to next trip: {len(r.deferred)} parcels "
          f"({', '.join(p.parcel_id for p in r.deferred[:12])}{' ...' if len(r.deferred) > 12 else ''})")
    print(f"Greedy (score/weight) baseline score: {r.greedy_score}  vs  DP optimum: {r.best_score}")

    banner("PHASE 3a: GRAPH + DIJKSTRA SHORTEST PATHS")
    g = r.graph
    print(f"Adjacency list ({g.num_nodes()} nodes, {g.num_edges()} edges)"
          + (":" if not big else " - first 6 nodes:"))
    for node in list(g.adj)[: (6 if big else None)]:
        nbrs = ", ".join(f"{v}({w})" for v, w in g.adj[node])
        print(f"  {node:<4}-> {nbrs}")
    depot = graph_data["depot"]
    print(f"\nShortest paths from depot {depot} to each stop:")
    for s in r.stops[1:(13 if big else None)]:
        path = " -> ".join(r.path_matrix[depot][s])
        print(f"  {depot} to {s:<4}: {r.dist_matrix[depot][s]:>4} km   via {path}")
    if not big:
        print("\nStop-to-stop distance matrix (km):")
        print("      " + "".join(f"{s:>6}" for s in r.stops))
        for a in r.stops:
            print(f"{a:>6}" + "".join(f"{r.dist_matrix[a][b]:>6}" for b in r.stops))

    banner("PHASE 3b: NEAREST-NEIGHBOUR TSP ROUTE")
    lim = 16 if big else None
    print(f"Stops to visit: {len(r.stops) - 1} customers + depot")
    print("Stop order : " + seq(r.tour, lim))
    print("Legs:" if not big else "First 10 legs:")
    for a, b in list(zip(r.tour, r.tour[1:]))[: (10 if big else None)]:
        print(f"  {a:>4} -> {b:<4} {r.dist_matrix[a][b]:>4} km   ({' -> '.join(r.path_matrix[a][b])})")
    print(f"Total route length (NN heuristic): {r.route_length} km")
    if r.tour_2opt:
        print(f"After 2-opt improvement          : {r.length_2opt} km   ({seq(r.tour_2opt, lim)})")
    if r.optimal_length is not None:
        ratio = r.route_length / r.optimal_length if r.optimal_length else 1
        print(f"Exact optimum (brute force)      : {r.optimal_length} km   -> NN ratio {ratio:.3f}")
    print(f"Full road-level route ({len(r.full_route) - 1} road segments): " + seq(r.full_route, lim))

    banner("RUNTIME OF EACH STEP")
    for step, t in r.timings.items():
        print(f"  {step:<24}{t * 1000:>10.3f} ms")
    print()
    return r


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
