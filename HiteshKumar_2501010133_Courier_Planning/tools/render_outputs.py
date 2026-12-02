"""Capture terminal output of the real program runs and save them as
text traces and terminal-style PNG screenshots, plus route-map images.

Run from the project root:  python tools/render_outputs.py
"""

import os
import subprocess
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from src.models import load_parcels, load_graph_json  # noqa: E402
from src.planner import plan_trip  # noqa: E402

TRACES = os.path.join(ROOT, "output", "traces")
SHOTS = os.path.join(ROOT, "output", "screenshots")
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"


def capture(cmd):
    res = subprocess.run([sys.executable] + cmd, cwd=ROOT, capture_output=True, text=True)
    return f"$ python {' '.join(cmd)}\n" + res.stdout + res.stderr


def to_png(text, path, max_lines=90):
    lines = text.rstrip("\n").split("\n")
    if len(lines) > max_lines:
        lines = lines[:max_lines] + ["... (trace continues, see output/traces/)"]
    font = ImageFont.truetype(FONT, 15)
    cw = font.getbbox("M")[2]
    lh = 20
    width = max(len(line) for line in lines) * cw + 40
    height = len(lines) * lh + 60
    img = Image.new("RGB", (max(width, 700), height), "#1e1e1e")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, img.width, 28], fill="#3a3a3a")
    for i, col in enumerate(["#ff5f56", "#ffbd2e", "#27c93f"]):
        d.ellipse([12 + i * 22, 8, 24 + i * 22, 20], fill=col)
    d.text((90, 6), "Terminal - courier_planner", font=ImageFont.truetype(FONT, 13), fill="#cccccc")
    y = 40
    for line in lines:
        color = "#d4d4d4"
        if line.startswith("$"):
            color = "#4ec9b0"
        elif line.startswith("=") or line.startswith(" PHASE") or line.startswith(" RUNTIME"):
            color = "#569cd6"
        elif line.startswith(("Selected", "Total route", "After 2-opt", "Exact optimum", "OK", "Ran ")):
            color = "#dcdcaa"
        d.text((20, y), line, font=font, fill=color)
        y += lh
    img.save(path)


def split_sections(text):
    """Split a main.py trace into chunks at the '=====' banners."""
    parts, current = [], []
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        if lines[i].startswith("=" * 20) and current and i + 1 < len(lines) and lines[i + 1].startswith((" PHASE", " RUNTIME")):
            parts.append("\n".join(current))
            current = []
        current.append(lines[i])
        i += 1
    parts.append("\n".join(current))
    return parts


def route_map(name):
    ps = load_parcels(os.path.join(ROOT, "data", f"{name}_parcels.csv"))
    gd = load_graph_json(os.path.join(ROOT, "data", f"{name}_graph.json"))
    r = plan_trip(ps, gd, use_two_opt=True)
    xy = gd["coords"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.6), dpi=130)
    for ax, tour, length, title in ((axes[0], r.tour, r.route_length, "Nearest-neighbour route"),
                                    (axes[1], r.tour_2opt, r.length_2opt, "After 2-opt improvement")):
        for u, v, w in gd["edges"]:
            ax.plot([xy[u][0], xy[v][0]], [xy[u][1], xy[v][1]], color="#d0d0d0", linewidth=1, zorder=1)
            if name == "small":
                ax.text((xy[u][0] + xy[v][0]) / 2, (xy[u][1] + xy[v][1]) / 2, str(w),
                        fontsize=7, color="#888888", ha="center", va="center",
                        bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none"))
        full = []
        for a, b in zip(tour, tour[1:]):
            full += r.path_matrix[a][b][(1 if full else 0):]
        ax.plot([xy[n][0] for n in full], [xy[n][1] for n in full], color="#257de0",
                linewidth=2.2, zorder=2, alpha=0.9)
        stops = set(r.stops)
        for n, (x, y) in xy.items():
            if n == gd["depot"]:
                ax.scatter(x, y, s=180, marker="s", color="#f47230", zorder=4, edgecolor="white", linewidth=2)
            elif n in stops:
                ax.scatter(x, y, s=90, color="#257de0", zorder=3, edgecolor="white", linewidth=2)
            else:
                ax.scatter(x, y, s=40, color="#bbbbbb", zorder=3, edgecolor="white", linewidth=1.5)
            if name == "small" or n in stops:
                ax.annotate(n, (x, y), xytext=(6, 6), textcoords="offset points", fontsize=8 if name == "small" else 6)
        if name == "small":
            for k, n in enumerate(tour[1:-1], 1):
                ax.annotate(str(k), xy[n], xytext=(-14, -14), textcoords="offset points", fontsize=8,
                            color="white", ha="center", va="center",
                            bbox=dict(boxstyle="circle,pad=0.2", fc="#191919", ec="none"))
        ax.set_title(f"{title}: {length} km", loc="left", fontsize=11, fontweight="bold")
        ax.set_xticks([])
        ax.set_yticks([])
        for s in ax.spines.values():
            s.set_color("#dddddd")
    fig.suptitle(f"{name.capitalize()} dataset: depot (square), delivery stops (blue), other locations (grey)",
                 fontsize=10, color="#666666", y=0.035)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    out = os.path.join(ROOT, "output", "charts", f"route_map_{name}.png")
    fig.savefig(out)
    plt.close(fig)
    return out


def main():
    os.makedirs(TRACES, exist_ok=True)
    os.makedirs(SHOTS, exist_ok=True)
    runs = [("small", ["main.py", "--dataset", "small", "--two-opt"]),
            ("medium", ["main.py", "--dataset", "medium", "--two-opt"]),
            ("large", ["main.py", "--dataset", "large", "--two-opt"])]
    for name, cmd in runs:
        text = capture(cmd)
        with open(os.path.join(TRACES, f"trace_{name}.txt"), "w") as f:
            f.write(text)
        for i, part in enumerate(split_sections(text), 1):
            to_png(part, os.path.join(SHOTS, f"{name}_{i}.png"))
        print(f"trace + screenshots for {name}")

    tests = capture(["-m", "unittest", "discover", "-s", "tests", "-v"])
    with open(os.path.join(TRACES, "unit_tests.txt"), "w") as f:
        f.write(tests)
    to_png(tests, os.path.join(SHOTS, "unit_tests.png"))

    bench = capture(["benchmark.py"])
    with open(os.path.join(TRACES, "benchmark_run.txt"), "w") as f:
        f.write(bench)
    to_png(bench, os.path.join(SHOTS, "benchmark_run.png"))

    for name in ("small", "medium"):
        print("route map:", route_map(name))


if __name__ == "__main__":
    main()
