# Intelligent Courier Planning System

**DAA Capstone Project**
**Name:** Hitesh Kumar
**Roll No:** 2501010133

A Python prototype that takes a list of parcels and a map of delivery points and produces

1. a **priority order** of parcels (merge sort),
2. an **optimal packing plan** for one delivery trip (0/1 knapsack, dynamic programming),
3. **shortest paths** between the depot and every customer (Dijkstra's algorithm), and
4. an **ordered delivery route** with its total length (nearest-neighbour TSP approximation, with optional 2-opt improvement).

It also benchmarks every step on small and large datasets and draws runtime charts.

All core algorithms are written by hand in plain Python (standard library only; `heapq` is used as the priority queue for Dijkstra). No `networkx` or other algorithm libraries are used.

---

## Run the website (for the demo)

The project includes a web dashboard that runs the same Python algorithms in `src/` and shows the results in your browser. It needs only Python 3.8 or newer: nothing to install.

```bash
cd HiteshKumar_2501010133_Courier_Planning
python app.py            # Windows: py app.py
```

The browser opens **http://127.0.0.1:8000** automatically (open it yourself if it does not). Press `Ctrl+C` in the terminal to stop. If port 8000 is busy: `python app.py --port 8080`.

What the website shows:

| Tab | What you can do |
| --- | --- |
| Route map | Pick the small, medium or large dataset (or a random one), change the van capacity, see the road map with the delivery route, switch nearest neighbour / 2-opt, and animate the van |
| Parcels & knapsack | Merge-sorted parcel list with DP and greedy loading decisions, add your own parcel and re-plan, full DP table with the backtrack path |
| Shortest paths | Every route leg with its Dijkstra road path, and the stop-to-stop distance matrix |
| Benchmarks | Runtime charts from `output/benchmark_results.csv`, or re-run the benchmark live |
| Console trace | The exact output of `python main.py` for the current run |
| Algorithms | The four algorithms, their complexity and the correctness tests |

How it works: `app.py` is a small server built on Python's `http.server`. The page in `static/index.html` calls `POST /api/plan`, which runs `main.py`'s planner (merge sort, knapsack DP, Dijkstra, nearest neighbour, 2-opt) and returns the result as JSON. `GET /api/benchmark` returns the saved benchmark and `POST /api/benchmark` runs `benchmark.run()` live.

---

## Project structure

```
courier_planner/
├── app.py                   # web dashboard server: python app.py -> http://127.0.0.1:8000
├── static/index.html        # the dashboard page (map, DP table, charts, trace)
├── main.py                  # run the full planner on a dataset (demo / output trace)
├── benchmark.py             # Phase 4: runtime tests on growing datasets + charts
├── requirements.txt
├── src/
│   ├── models.py            # Parcel class, CSV / JSON loaders
│   ├── sorting.py           # merge sort (used), insertion sort & quick sort (comparison)
│   ├── knapsack.py          # 0/1 knapsack DP (2-D table + backtrack), 1-D DP, greedy baseline
│   ├── graph.py             # adjacency-list graph, Dijkstra, path rebuild, distance matrix
│   ├── tsp.py               # nearest-neighbour tour, 2-opt, brute-force check
│   ├── planner.py           # integrates all steps into one pipeline
│   └── datagen.py           # random dataset generator
├── data/                    # sample datasets
│   ├── small_parcels.csv   small_graph.json    (10 parcels, 9 locations, 20 kg van)
│   ├── medium_parcels.csv  medium_graph.json   (60 parcels, 30 locations, 80 kg van)
│   └── large_parcels.csv   large_graph.json    (500 parcels, 150 locations, 400 kg van)
├── tests/test_algorithms.py # correctness tests (unittest)
├── tools/
│   ├── make_sample_data.py  # regenerates data/
│   └── render_outputs.py    # captures traces, screenshots and route maps
├── output/
│   ├── traces/              # captured terminal output (.txt)
│   ├── screenshots/         # terminal screenshots (.png)
│   ├── charts/              # runtime charts and route maps (.png)
│   └── benchmark_results.csv
└── docs/
    ├── Phase1_Design_Document.pdf / .md
    └── Final_Report.pdf / .docx / .md
```

## Execution steps

**Requirements:** Python 3.8 or newer.

```bash
# 1. (optional) create a virtual environment
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

# 2. install chart libraries (only needed for benchmark.py and tools/)
pip install -r requirements.txt

# 3. run the planner on the small sample (prints DP table, paths, route)
python main.py

# 4. other datasets / options
python main.py --dataset medium
python main.py --dataset large --two-opt
python main.py --parcels my_parcels.csv --graph my_graph.json

# 5. run the correctness tests
python -m unittest discover -s tests -v

# 6. run the performance tests and draw charts (about 10 seconds)
python benchmark.py

# 7. (optional) regenerate datasets, traces, screenshots and route maps
python tools/make_sample_data.py
python tools/render_outputs.py
```

`main.py` itself needs nothing outside the standard library.

## Input format

**Parcels (CSV)**

| column | meaning |
|---|---|
| `parcel_id` | unique id, e.g. `P001` |
| `destination` | node id in the graph, e.g. `C4` |
| `weight` | kg, integer |
| `priority` | 1 (low) to 5 (critical) |
| `deadline` | hours from dispatch |

**Graph (JSON)**

```json
{
  "depot": "D",
  "vehicle_capacity": 20,
  "nodes": ["D", "C1", "C2"],
  "coords": {"D": [50, 50], "C1": [96, 16], "C2": [95, 43]},
  "edges": [["D", "C1", 34], ["C1", "C2", 9]]
}
```
Edges are undirected roads; the third value is the distance in km. `coords` is only used to draw route maps.

## Sample result (small dataset)

```
Selected 6 parcels  |  load 19/20 kg  |  total score 230
Greedy (score/weight) baseline score: 225  vs  DP optimum: 230
Stop order : D -> C4 -> C5 -> C2 -> C8 -> C6 -> C3 -> D
Total route length (NN heuristic): 267 km
After 2-opt improvement          : 240 km
Exact optimum (brute force)      : 240 km   -> NN ratio 1.113
```

Full traces are in `output/traces/`, screenshots in `output/screenshots/`, charts in `output/charts/`.

## Algorithms and complexity

| Step | Algorithm | Time | Space |
|---|---|---|---|
| Prioritise parcels | Merge sort, key = (deadline, -priority) | O(n log n) | O(n) |
| Choose parcels for the trip | 0/1 knapsack DP | O(n·W) | O(n·W) |
| Shortest paths | Dijkstra with binary heap, once per stop | O(k·(V+E) log V) | O(V) |
| Delivery order | Nearest-neighbour TSP | O(k²) | O(k) |
| Optional improvement | 2-opt | O(k²) per pass | O(k) |

n = parcels, W = vehicle capacity (kg), V/E = graph nodes/edges, k = delivery stops.

See `docs/Final_Report.pdf` for the full write-up of all five phases.
