---
title: "Intelligent Courier Planning System"
subtitle: "DAA Capstone Project: Final Report"
author: "Name: Hitesh Kumar | Roll No: 2501010133"
---

# Abstract

This project builds a Python prototype of a courier planning system. Given a list of parcels and a road map of delivery points, it (1) ranks parcels by urgency with **merge sort**, (2) picks the best set of parcels for one van trip using **0/1 knapsack dynamic programming**, (3) computes shortest road distances with **Dijkstra's algorithm**, and (4) builds a delivery route with the **nearest-neighbour TSP approximation**, improved optionally with 2-opt. Every algorithm is implemented by hand in standard Python. The system was tested for correctness against brute force and Floyd-Warshall, and benchmarked from 10 to 2,000 parcels. On the small sample the van carries a load worth 230 points (greedy would get 225), and the nearest-neighbour route is 267 km against an optimum of 240 km, which 2-opt reaches.

# Phase 1: Courier problem design and planning

The full design is in *Phase1_Design_Document.pdf*. In summary:

* **Problem:** one van at depot `D`, limited capacity in kg, many parcels with destination, weight, priority (1-5) and deadline (hours). Decide which parcels to load and in what order to visit customers.
* **Data design:** parcels in CSV; map in JSON (nodes, coordinates, weighted undirected edges), stored in memory as an adjacency list. Knapsack value = score = priority x 10 + urgency bonus (10 if due within 4 h, 5 if within 8 h).
* **Algorithms:** merge sort, 0/1 knapsack DP, Dijkstra, nearest-neighbour TSP (+ 2-opt).
* **Pipeline:** sort -> knapsack -> stops = depot + destinations of chosen parcels -> Dijkstra from each stop gives a k x k distance matrix -> nearest-neighbour tour on that matrix -> expand each leg into its road path.

| Dataset | Parcels | Locations | Roads | Van capacity |
|---|---|---|---|---|
| small | 10 | 9 | 16 | 20 kg |
| medium | 60 | 30 | 64 | 80 kg |
| large | 500 | 150 | 342 | 400 kg |

# Phase 2: Package prioritisation and box filling

## 2.1 Sorting parcels

**Sort key:** earliest deadline first; for equal deadlines, higher priority first, i.e. key = (deadline, -priority).

**Why merge sort?**

| Algorithm | Best | Average | Worst | Stable | Comment |
|---|---|---|---|---|---|
| Insertion sort | O(n) | O(n^2) | O(n^2) | yes | fine for 10 items, far too slow at 2,000 |
| Quick sort | O(n log n) | O(n log n) | O(n^2) | no | fast on average, but worst case and not stable |
| Heap sort | O(n log n) | O(n log n) | O(n log n) | no | not stable |
| **Merge sort** | O(n log n) | O(n log n) | O(n log n) | **yes** | guaranteed time, keeps booking order for ties |

Stability matters here: two parcels with the same deadline and priority keep the order in which they were booked, which is fair to customers. The guaranteed O(n log n) bound means a bad input (for example a list already sorted by deadline) cannot slow the system down.

Sorted output on the small dataset:

![Merge sort output, small dataset](../output/screenshots/small_2.png){width=75%}

## 2.2 Choosing parcels with 0/1 knapsack DP

Each parcel is either loaded completely or not at all, so this is the **0/1 knapsack problem**.

* dp[i][w] = best total score using only the first i parcels (in priority order) with capacity w.
* dp[0][w] = 0.
* dp[i][w] = dp[i-1][w] if weight_i > w, otherwise max(dp[i-1][w], dp[i-1][w - weight_i] + score_i).
* Answer = dp[n][W]. Walking back from dp[n][W]: if dp[i][w] differs from dp[i-1][w], parcel i was taken, and w decreases by its weight.

Time O(nW), space O(nW). For the small dataset the table is 11 x 21:

![DP table and packing plan, small dataset (capacity 20 kg)](../output/screenshots/small_3.png){width=95%}

**Packing plan (small dataset):** P002, P003, P007, P001, P008, P004. Load 19/20 kg, total score **230**. P006, P010, P005 and P009 are deferred to the next trip.

**Why DP and not greedy?** Taking parcels by best score-per-kg gives only 225 on the same data: it fills the van with light parcels first and then cannot fit the best remaining combination. DP checks every capacity for every prefix of parcels and is guaranteed optimal. On medium (60 parcels, 80 kg) the van is filled to 80/80 kg with 28 parcels (score 1,180), and on large (500 parcels, 400 kg) with 171 parcels (score 6,935).

# Phase 3: Route maker and graph processing

## 3.1 Graph representation

The road map is an undirected weighted graph in an adjacency list. Small dataset:

```
D   -> C3(35), C4(19), C5(49), C8(34)
C1  -> C5(26), C7(19)
C2  -> C6(24), C7(9), C8(13)
C3  -> C4(37), C8(65), D(35)
C4  -> C3(37), C5(31), C6(54), D(19)
C5  -> C1(26), C4(31), D(49)
C6  -> C2(24), C4(54), C7(33), C8(25)
C7  -> C1(19), C2(9), C6(33), C8(18)
C8  -> C2(13), C3(65), C6(25), C7(18), D(34)
```

## 3.2 Dijkstra's shortest paths

Dijkstra uses a binary heap (`heapq`) as the priority queue: pop the closest unfinished node, relax its roads, push improved distances; stale heap entries are skipped. A `prev` map stores the previous node so each path can be rebuilt. Running it from each of the k stops gives a k x k matrix of road distances.

![Dijkstra output: paths from depot and stop-to-stop matrix](../output/screenshots/small_4.png){width=80%}

Note that D to C2 is 47 km via C8, and D to C6 is 59 km via C8; there are no direct roads, which is why shortest paths (not straight lines) are needed.

## 3.3 Nearest-neighbour TSP route

Starting at the depot, the van always goes to the closest unvisited stop (by Dijkstra distance), and finally returns to the depot.

![Nearest-neighbour route and route length](../output/screenshots/small_5.png){width=95%}

**Final route (small dataset):** D -> C4 -> C5 -> C2 -> C8 -> C6 -> C3 -> D, **267 km**. Road-level route: D -> C4 -> C5 -> C1 -> C7 -> C2 -> C8 -> C6 -> C8 -> C3 -> D.

Brute force over all 720 orders gives an optimum of **240 km**, so the heuristic is 11.3% longer. The weakness is visible in the map: nearest neighbour leaves C3 for last and must make the long 90 km C6 -> C3 leg. Running 2-opt on the same tour removes this crossing and reaches the optimum, 240 km (D -> C8 -> C6 -> C2 -> C5 -> C4 -> C3 -> D).

![Route map of the small dataset, before and after 2-opt (numbers show visiting order)](../output/charts/route_map_small.png)

![Route map of the medium dataset (60 parcels, 17 customer stops): 462 km NN, 424 km after 2-opt](../output/charts/route_map_medium.png)

# Phase 4: Performance testing and optimisation

## 4.1 Test cases and correctness evidence

`tests/test_algorithms.py` contains 8 automated tests; all pass.

| Test | What is checked | Reference |
|---|---|---|
| Sorting vs built-in | merge, insertion and quick sort on 20 random lists (0-80 parcels) | Python `sorted()` |
| Stability | 10 parcels with identical keys keep input order | expected order |
| Order rule | deadline first, then higher priority | hand-made case |
| Knapsack vs brute force | 25 random cases, up to 12 parcels, capacity 0-30: same optimum, chosen set within capacity and adding up to the score; 1-D DP equal; greedy never better | all 2^n subsets |
| Knapsack edge cases | empty list, zero capacity | 0 |
| Dijkstra vs Floyd-Warshall | 10 random 25-node graphs, all pairs; each returned path really has that length | Floyd-Warshall |
| Unreachable node | distance is infinity | expected |
| TSP | tour starts and ends at depot and visits each stop once; NN >= optimum; 2-opt <= NN | brute force |

The benchmark script also asserts at every size that merge sort and insertion sort agree with `sorted()`, that the 2-D and 1-D DP give the same optimum, and that greedy never beats DP.

![Unit test run](../output/screenshots/unit_tests.png){width=80%}

## 4.2 Runtime of the major steps

Datasets were generated with n parcels, n/4 locations and capacity W = 2n kg (about 40% of the total parcel weight). Times are the best of three runs (one run for n >= 1000), in milliseconds, on a cloud Linux machine with Python 3.13.

| n parcels | locations | stops | Merge sort | Knapsack DP | Dijkstra (all stops) | NN-TSP | 2-opt |
|---|---|---|---|---|---|---|---|
| 10 | 10 | 4 | 0.007 | 0.017 | 0.028 | 0.002 | 0.005 |
| 50 | 12 | 10 | 0.043 | 0.39 | 0.093 | 0.005 | 0.021 |
| 100 | 25 | 21 | 0.10 | 1.59 | 0.45 | 0.015 | 0.066 |
| 250 | 62 | 55 | 0.31 | 11.6 | 3.26 | 0.078 | 0.34 |
| 500 | 125 | 110 | 0.63 | 51.9 | 14.6 | 0.29 | 2.89 |
| 1,000 | 250 | 220 | 1.54 | 247 | 99.6 | 2.55 | 25.8 |
| 2,000 | 500 | 447 | 5.16 | 1,275 | 356 | 5.85 | 71.0 |

![Runtime of each major step](../output/charts/2_major_steps_runtime.png){width=85%}

**Observations**

* **Knapsack DP is the most expensive step.** With W = 2n its cost O(nW) grows like n^2: doubling n from 1,000 to 2,000 multiplies the time by about 5 (247 to 1,275 ms), close to the expected 4x.
* **Dijkstra is second.** It runs once per stop, so the cost is about k (V + E) log V; with k and V both growing with n this is also close to quadratic.
* **Sorting is cheap:** 5 ms for 2,000 parcels, as expected for O(n log n).
* **Nearest neighbour is O(k^2)** but k is small, so it stays under 6 ms. 2-opt costs more (71 ms at 447 stops) but shortens the route by up to 13% (5 to 13% from 50 parcels upwards).

![Share of total time per step on the three sample datasets](../output/charts/6_step_share_sample_datasets.png){width=85%}

## 4.3 Comparison of alternatives

![Sorting algorithms compared](../output/charts/1_sorting_comparison.png){width=85%}

Insertion sort is fastest at n = 10 but takes 129 ms at n = 2,000, 25 times slower than merge sort, confirming O(n^2). Quick sort is a little faster than merge sort here, but it is not stable and has an O(n^2) worst case. Python's built-in Timsort (a merge/insertion hybrid written in C) is fastest and is the practical choice in production.

![Knapsack: 2-D DP, 1-D DP and greedy](../output/charts/3_knapsack_runtime.png){width=85%}

The 1-D DP is about 2x faster and uses O(W) memory instead of O(nW) (8 million cells at n = 2,000), but it cannot recover which parcels were chosen without extra work. Greedy is hundreds to thousands of times faster but not always optimal (225 vs 230 on the small sample, 1,070 vs 1,075 at n = 50).

![Route length: nearest neighbour vs 2-opt](../output/charts/4_route_length_nn_vs_2opt.png){width=85%}

![Nearest-neighbour approximation ratio on 30 random 9-node graphs](../output/charts/5_nn_approximation_ratio.png){width=85%}

On 30 random 9-node graphs, nearest neighbour was on average **6.6%** longer than the optimal tour (worst case 19.6%). After 2-opt the average gap fell to **0.4%** (worst 3.3%).

## 4.4 Optimisation suggestions

1. **Knapsack memory and time.** Use the 1-D DP (O(W) memory) plus a separate bit table of decisions to recover the chosen parcels with one bit per cell. Scale weights to coarser units (for example 0.5 kg) or divide capacity by the GCD of weights to shrink W. For very large W, use an FPTAS (scale the scores) or branch and bound.
2. **Fewer Dijkstra runs.** Stop Dijkstra early once all stops have been settled, instead of finishing the whole graph. For many stops, A* with straight-line distance as heuristic, or precomputed shortest paths for frequent locations (cache between trips), would cut the cost a lot.
3. **Better routes.** Always run 2-opt after nearest neighbour: in our tests it removed almost the whole gap to optimum for a small extra cost. Or-opt, or starting nearest neighbour from several different stops and keeping the best tour, are further cheap improvements. For exact answers on up to about 15 stops, Held-Karp DP (O(2^k k^2)) can be used.
4. **Real-world constraints.** Add time windows (deadline-aware routing), multiple vans (split chosen parcels with clustering, then route each), and volume as a second knapsack dimension.
5. **Engineering.** Use Python's built-in `sorted()` (Timsort, in C) and NumPy arrays for the DP table in production; keep hand-written versions for teaching.

# Phase 5: Final report and demonstration

## 5.1 Running the system

```bash
pip install -r requirements.txt     # only for charts
python main.py                      # small dataset demo
python main.py --dataset large --two-opt
python -m unittest discover -s tests -v
python benchmark.py
```

## 5.2 Demonstration screenshots

Header and dataset summary:

![Program start (small dataset)](../output/screenshots/small_1.png){width=70%}

Runtime summary of the small run:

![Runtime of each step, small dataset](../output/screenshots/small_6.png){width=55%}

Large dataset (500 parcels, 150 locations): DP table too big to print, so its size is reported instead; 171 parcels selected, 101 stops, NN route 1,363 km, 1,291 km after 2-opt.

![Large dataset run: knapsack step](../output/screenshots/large_3.png){width=95%}

![Large dataset run: route step](../output/screenshots/large_5.png){width=95%}

Benchmark run:

![Benchmark output](../output/screenshots/benchmark_run.png){width=100%}

Full text traces of every run are included in `output/traces/`.

## 5.3 Explanation of the results

* **Prioritisation:** parcels due in 2 hours come first; inside the same deadline the higher-priority parcel comes first (P002, priority 4, before P003 and P007, priority 2), and equal parcels keep their booking order.
* **Packing:** the van carries 19 of 20 kg. The DP keeps all three 2-hour parcels and the high-priority P008 even though its deadline is 48 h, because its score (50) per kg (2 kg) is excellent. Heavy, low-score parcels such as P006 (8 kg, score 20) and P009 (8 kg, score 20) wait for the next trip.
* **Routing:** the van visits 6 customers in 267 km using the nearest-neighbour rule. It is fast and close to optimal (11% above the 240 km optimum here, 6.6% on average), and 2-opt closes the gap.
* **Scalability:** a full plan for 500 parcels takes about 60 ms; for 2,000 parcels about 1.7 s, dominated by the knapsack DP.

## 5.4 Originality

All code was written for this project: merge sort, insertion sort, quick sort, the knapsack DP and its table printer, the adjacency-list graph, Dijkstra with path rebuilding, nearest neighbour, 2-opt, the brute-force checkers, the dataset generator and the charts. Only the Python standard library (`csv`, `json`, `heapq`, `itertools`, `random`, `time`) is used for the algorithms; matplotlib and Pillow are used only to draw charts and screenshots.

## 5.5 Conclusion

The project shows how four classic algorithm design techniques fit together in one practical system: divide and conquer (merge sort) to order the work, dynamic programming to make the best loading decision, a greedy graph algorithm (Dijkstra) for exact shortest paths, and a greedy approximation (nearest neighbour) for an NP-hard routing problem. The benchmarks confirm the theoretical complexities and show where to optimise next: the O(nW) knapsack table and repeated Dijkstra runs.

# References

1. T. H. Cormen, C. E. Leiserson, R. L. Rivest, C. Stein, *Introduction to Algorithms*, 3rd ed., MIT Press, 2009 (merge sort, dynamic programming, Dijkstra).
2. E. Horowitz, S. Sahni, S. Rajasekaran, *Fundamentals of Computer Algorithms*, Galgotia, 2008.
3. D. S. Johnson, L. A. McGeoch, "The Traveling Salesman Problem: A Case Study in Local Optimization", 1997 (nearest neighbour and 2-opt).
4. Python Software Foundation, *heapq: Heap queue algorithm*, Python 3 documentation.
