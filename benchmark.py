"""Phase 4 - Performance testing.

Generates datasets of increasing size, times every major step, checks
correctness on the way, writes output/benchmark_results.csv and draws
charts into output/charts/.

Author : Hitesh Kumar  |  Roll No: 2501010133
Usage  : python benchmark.py            (about 1 minute)
         python benchmark.py --quick    (smaller sizes)
"""

import argparse
import csv
import os
import time

try:  # charts are optional: the web app (app.py) only needs run()
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt  # noqa: E402
except ImportError:
    plt = None

from src.datagen import generate_graph, generate_parcels  # noqa: E402
from src.models import Parcel, load_parcels, load_graph_json  # noqa: E402
from src.sorting import merge_sort, insertion_sort, quick_sort, priority_key  # noqa: E402
from src.knapsack import knapsack_01, knapsack_value_only, greedy_by_ratio  # noqa: E402
from src.graph import DeliveryGraph, shortest_path_table  # noqa: E402
from src.tsp import nearest_neighbor_tour, tour_length, two_opt, brute_force_tour  # noqa: E402
from src.planner import plan_trip  # noqa: E402

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "output")
CHARTS = os.path.join(OUT, "charts")

# fixed categorical colour order (colour-blind checked palette)
C = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"


def timed(fn, *args, repeat=3):
    """Run fn several times and keep the fastest time (less noise)."""
    best, result = float("inf"), None
    for _ in range(repeat):
        t0 = time.perf_counter()
        result = fn(*args)
        best = min(best, time.perf_counter() - t0)
    return best, result


def run(sizes):
    rows = []
    for n in sizes:
        nodes = max(10, n // 4)
        graph = generate_graph(nodes, seed=n)
        cap = 2 * n                                  # ~40% of total parcel weight
        graph["vehicle_capacity"] = cap
        parcels = [Parcel(**r) for r in generate_parcels(n, graph, seed=n)]
        rep = 3 if n <= 500 else 1

        t_merge, sorted_ps = timed(merge_sort, parcels, priority_key, repeat=rep)
        t_quick, _ = timed(quick_sort, parcels, priority_key, repeat=rep)
        t_ins, ins = timed(insertion_sort, parcels, priority_key, repeat=rep)
        t_builtin, ref = timed(lambda p: sorted(p, key=priority_key), parcels, repeat=rep)
        assert sorted_ps == ref and ins == ref, "sorting mismatch"

        t_dp, (best, chosen, _) = timed(knapsack_01, sorted_ps, cap, repeat=rep)
        t_dp1d, best1d = timed(knapsack_value_only, sorted_ps, cap, repeat=rep)
        t_greedy, (g_score, _) = timed(greedy_by_ratio, sorted_ps, cap, repeat=rep)
        assert best == best1d and g_score <= best and sum(p.weight for p in chosen) <= cap

        g = DeliveryGraph.from_dict(graph)
        stops = ["D"] + sorted({p.destination for p in chosen} - {"D"})
        t_dij, (dist, _) = timed(shortest_path_table, g, stops, repeat=rep)
        t_nn, tour = timed(nearest_neighbor_tour, dist, "D", stops, repeat=rep)
        nn_len = tour_length(dist, tour)
        t_2opt, tour2 = timed(two_opt, dist, tour, repeat=1)
        len2 = tour_length(dist, tour2)

        rows.append(dict(n=n, nodes=nodes, edges=g.num_edges(), capacity=cap, stops=len(stops) - 1,
                         merge_ms=t_merge * 1e3, quick_ms=t_quick * 1e3, insertion_ms=t_ins * 1e3,
                         builtin_ms=t_builtin * 1e3, dp_ms=t_dp * 1e3, dp1d_ms=t_dp1d * 1e3,
                         greedy_ms=t_greedy * 1e3, dijkstra_ms=t_dij * 1e3, nn_ms=t_nn * 1e3,
                         twoopt_ms=t_2opt * 1e3, dp_score=best, greedy_score=g_score,
                         nn_km=nn_len, twoopt_km=len2))
        print(f"n={n:>5}  nodes={nodes:>4}  stops={len(stops) - 1:>4}  "
              f"sort={t_merge * 1e3:8.2f}ms  dp={t_dp * 1e3:9.2f}ms  dijkstra={t_dij * 1e3:9.2f}ms  "
              f"nn={t_nn * 1e3:7.2f}ms  2opt={t_2opt * 1e3:9.2f}ms  | DP {best} vs greedy {g_score} | "
              f"NN {nn_len} km vs 2-opt {len2} km")
    return rows


def nn_vs_optimal(trials=30):
    """Approximation quality of NN on small instances where brute force is possible."""
    ratios, ratios2 = [], []
    for seed in range(trials):
        data = generate_graph(9, seed=seed)
        g = DeliveryGraph.from_dict(data)
        dist, _ = shortest_path_table(g, data["nodes"])
        tour = nearest_neighbor_tour(dist, "D", data["nodes"])
        _, opt = brute_force_tour(dist, "D", data["nodes"])
        ratios.append(tour_length(dist, tour) / opt)
        ratios2.append(tour_length(dist, two_opt(dist, tour)) / opt)
    return ratios, ratios2


# ---------------------------------------------------------------- charts ---
def style(ax, title, xlabel, ylabel):
    ax.set_title(title, loc="left", fontsize=12, color=TEXT, fontweight="bold", pad=12)
    ax.set_xlabel(xlabel, color=MUTED)
    ax.set_ylabel(ylabel, color=MUTED)
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#bbbbbb")
    ax.tick_params(colors=MUTED)


def line_chart(rows, series, title, ylabel, fname, logy=True):
    fig, ax = plt.subplots(figsize=(8, 4.8), dpi=130)
    xs = [r["n"] for r in rows]
    for i, (key, label) in enumerate(series):
        ys = [r[key] for r in rows]
        ax.plot(xs, ys, color=C[i], linewidth=2, marker="o", markersize=5, label=label)
        ax.annotate(label, (xs[-1], ys[-1]), xytext=(6, 0), textcoords="offset points",
                    va="center", fontsize=8.5, color=TEXT)
    ax.set_xscale("log")
    if logy:
        ax.set_yscale("log")
    style(ax, title, "Number of parcels n (log scale)", ylabel)
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    ax.margins(x=0.18)
    fig.tight_layout()
    fig.savefig(os.path.join(CHARTS, fname))
    plt.close(fig)


def draw_charts(rows, ratios, ratios2):
    os.makedirs(CHARTS, exist_ok=True)
    line_chart(rows, [("merge_ms", "Merge sort (chosen)"), ("quick_ms", "Quick sort"),
                      ("insertion_ms", "Insertion sort"), ("builtin_ms", "Python sorted() (Timsort)")],
               "Sorting algorithms: runtime vs input size", "Time (ms, log scale)",
               "1_sorting_comparison.png")
    line_chart(rows, [("merge_ms", "Sorting (merge sort)"), ("dp_ms", "Knapsack DP"),
                      ("dijkstra_ms", "Dijkstra (all stops)"), ("nn_ms", "NN-TSP route"),
                      ("twoopt_ms", "2-opt improvement")],
               "Runtime of each major step", "Time (ms, log scale)", "2_major_steps_runtime.png")
    line_chart(rows, [("dp_ms", "2-D DP table (with backtracking)"), ("dp1d_ms", "1-D DP (value only)"),
                      ("greedy_ms", "Greedy score/weight")],
               "Knapsack: DP vs greedy runtime", "Time (ms, log scale)", "3_knapsack_runtime.png")

    # route length NN vs 2-opt (grouped bars)
    fig, ax = plt.subplots(figsize=(8, 4.8), dpi=130)
    labels = [str(r["n"]) for r in rows]
    x = range(len(rows))
    w = 0.38
    ax.bar([i - w / 2 for i in x], [r["nn_km"] for r in rows], w - 0.02, color=C[0], label="Nearest neighbour")
    ax.bar([i + w / 2 for i in x], [r["twoopt_km"] for r in rows], w - 0.02, color=C[1], label="NN + 2-opt")
    for i, r in enumerate(rows):
        gain = 100 * (r["nn_km"] - r["twoopt_km"]) / r["nn_km"]
        ax.annotate(f"-{gain:.0f}%" if gain >= 0.5 else "same", (i + w / 2, r["twoopt_km"]), xytext=(0, 3),
                    textcoords="offset points", ha="center", fontsize=8, color=MUTED)
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels)
    style(ax, "Route length: nearest neighbour vs 2-opt", "Number of parcels n", "Route length (km)")
    ax.legend(frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(CHARTS, "4_route_length_nn_vs_2opt.png"))
    plt.close(fig)

    # approximation ratio on small instances
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=130)
    idx = range(1, len(ratios) + 1)
    ax.plot(idx, ratios, color=C[0], linewidth=2, marker="o", markersize=5, label="Nearest neighbour / optimum")
    ax.plot(idx, ratios2, color=C[1], linewidth=2, marker="o", markersize=5, label="NN + 2-opt / optimum")
    ax.axhline(1.0, color="#999999", linewidth=1, linestyle="--")
    style(ax, "Approximation ratio vs exact (brute-force) tour, 9-node graphs",
          "Test graph (seed)", "Tour length / optimal length")
    ax.legend(frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(CHARTS, "5_nn_approximation_ratio.png"))
    plt.close(fig)

    # share of total time per step for the three sample datasets
    names, shares = [], []
    steps = ["Sorting (merge sort)", "Knapsack DP", "Dijkstra (all stops)", "NN-TSP route"]
    for name in ("small", "medium", "large"):
        ps = load_parcels(os.path.join(ROOT, "data", f"{name}_parcels.csv"))
        gd = load_graph_json(os.path.join(ROOT, "data", f"{name}_graph.json"))
        best = None
        for _ in range(5):
            r = plan_trip(ps, gd)
            if best is None or sum(r.timings.values()) < sum(best.values()):
                best = r.timings
        names.append(f"{name}\n({len(ps)} parcels)")
        shares.append([best[s] * 1e3 for s in steps])
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=130)
    left = [0.0] * len(names)
    for j, s in enumerate(steps):
        vals = [100 * sh[j] / sum(sh) for sh in shares]
        ax.barh(names, vals, left=left, color=C[j], label=s, edgecolor="white", linewidth=2)
        for i, v in enumerate(vals):
            if v > 7:
                ax.text(left[i] + v / 2, i, f"{v:.0f}%", ha="center", va="center", fontsize=8.5, color="white")
        left = [a + b for a, b in zip(left, vals)]
    style(ax, "Share of total planning time per step (sample datasets)", "Percent of total time", "")
    ax.grid(axis="y", visible=False)
    ax.invert_yaxis()
    ax.legend(frameon=False, fontsize=8.5, ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.18))
    fig.tight_layout()
    fig.savefig(os.path.join(CHARTS, "6_step_share_sample_datasets.png"))
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()
    sizes = [10, 50, 100, 250, 500] if args.quick else [10, 50, 100, 250, 500, 1000, 2000]
    os.makedirs(OUT, exist_ok=True)
    print("Benchmarking (times are the best of several runs)\n")
    rows = run(sizes)
    with open(os.path.join(OUT, "benchmark_results.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})
    ratios, ratios2 = nn_vs_optimal()
    print(f"\nNN vs optimum on 30 small graphs: mean ratio {sum(ratios) / len(ratios):.3f}, "
          f"worst {max(ratios):.3f}; with 2-opt mean {sum(ratios2) / len(ratios2):.3f}, "
          f"worst {max(ratios2):.3f}")
    if plt is None:
        print("matplotlib not installed: skipped charts (pip install -r requirements.txt)")
        print("Saved output/benchmark_results.csv")
        return
    draw_charts(rows, ratios, ratios2)
    print("Saved output/benchmark_results.csv and charts in output/charts/")


if __name__ == "__main__":
    main()
