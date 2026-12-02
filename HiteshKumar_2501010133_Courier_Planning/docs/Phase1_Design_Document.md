---
title: "Phase 1: Courier Problem Design and Planning"
subtitle: "Intelligent Courier Planning System (DAA Capstone)"
author: "Hitesh Kumar | Roll No: 2501010133"
---

# 1. Problem statement

A courier company has one delivery van at a depot. Every morning it receives a list of parcels. Each parcel must go to a customer location, has a weight, a priority and a delivery deadline. The van can only carry a limited weight, so not every parcel fits into one trip.

The system must answer three questions for each trip:

1. **Which parcels are most urgent?** (prioritisation)
2. **Which parcels should be loaded so the trip is as valuable as possible without overloading the van?** (packing)
3. **In which order should the van visit the customers so that the total distance is short?** (routing)

The input is a parcel list and a road map. The output is a packing plan, a delivery order, the road path of every leg and the total route length.

# 2. Data design

## 2.1 Parcel attributes

| Attribute | Type | Example | Why it is needed |
|---|---|---|---|
| `parcel_id` | string | P003 | identify the parcel |
| `destination` | string (graph node) | C4 | links the parcel to the map |
| `weight` | integer, kg | 5 | knapsack "weight"; integer so the DP table has whole-number columns |
| `priority` | integer 1 to 5 | 2 | business importance (5 = critical, e.g. medicine) |
| `deadline` | integer, hours | 2 | promised delivery time; used for sorting |

A derived **score** is used as the knapsack "value":

score = priority x 10 + urgency bonus, where the urgency bonus is 10 if the deadline is within 4 hours, 5 if within 8 hours, otherwise 0.

So a priority 4 parcel due in 2 hours scores 50, while a priority 1 parcel due in 2 days scores 10. This makes the DP prefer urgent and important parcels.

Parcels are stored in a **CSV file** (one row per parcel) because it is easy to edit in Excel and read with Python's `csv` module.

## 2.2 Delivery points and graph format

* **Nodes:** the depot `D` and customer locations `C1, C2, ...`.
* **Edges:** two-way roads between locations, weighted by distance in km.
* Not every pair of locations has a direct road, so the graph is **sparse** and shortest paths may go through other nodes.

The graph is stored in a **JSON file**:

```json
{
  "depot": "D",
  "vehicle_capacity": 20,
  "nodes": ["D", "C1", "C2", "..."],
  "coords": {"D": [50, 50], "C1": [96, 16]},
  "edges": [["D", "C4", 19], ["C4", "C5", 31]]
}
```

In memory it is turned into an **adjacency list** (`dict: node -> list of (neighbour, km)`). For a road map E is close to V, so the adjacency list uses O(V + E) memory instead of O(V^2) for a matrix, and Dijkstra only scans real roads.

## 2.3 Sample datasets

| Dataset | Parcels | Locations | Roads | Van capacity |
|---|---|---|---|---|
| small | 10 | 9 | 16 | 20 kg |
| medium | 60 | 30 | 64 | 80 kg |
| large | 500 | 150 | 342 | 400 kg |

They are created by `tools/make_sample_data.py` with a fixed random seed, so they are reproducible. Locations are placed on a 100 x 100 km map; roads join each location to its nearest neighbours plus a chain through all locations so the graph is always connected.

# 3. Algorithm selection

| Sub-problem | Chosen algorithm | Complexity | Why this one |
|---|---|---|---|
| Order parcels by urgency | **Merge sort** on key (deadline ascending, priority descending) | O(n log n) always | Guaranteed O(n log n) even on bad input (quick sort can be O(n^2)); **stable**, so parcels with equal key keep booking order (fair, first-come-first-served); simple to code. Insertion sort is O(n^2), only good for tiny lists. |
| Choose parcels for one trip | **0/1 knapsack, dynamic programming** | O(n W) | A parcel is either loaded or not (cannot load half), so it is 0/1 knapsack. Greedy by score/weight is *not* optimal for 0/1; brute force is O(2^n). DP gives the exact optimum in pseudo-polynomial time, and W (van capacity in kg) is small. |
| Distance between two stops | **Dijkstra's algorithm** with a binary heap | O((V + E) log V) per source | All road lengths are positive, which is exactly when Dijkstra is correct. Faster than Bellman-Ford O(VE); running it only from the k stops is cheaper than Floyd-Warshall O(V^3) on the whole map. |
| Order of visiting stops | **Nearest-neighbour TSP heuristic** | O(k^2) | Finding the optimal tour is NP-hard (brute force is O(k!)). Nearest neighbour is easy to explain, very fast, and usually within 10-25% of optimum. 2-opt is added later as an improvement. |

# 4. How the algorithms work together

```
   parcels.csv                         graph.json
        |                                   |
        v                                   |
 [1] MERGE SORT                             |
     key = (deadline, -priority)            |
        |  prioritised parcel list          |
        v                                   |
 [2] 0/1 KNAPSACK DP                        |
     capacity = van limit                   |
        |  packing plan (chosen parcels)    |
        |  + deferred parcels (next trip)   |
        v                                   v
     stop list = depot + unique  ---> [3] DIJKSTRA from each stop
     destinations of chosen parcels       |  k x k distance matrix
                                          |  + actual road paths
                                          v
                                 [4] NEAREST-NEIGHBOUR TSP
                                     start/end at depot
                                          |
                                          v
                     ordered route, legs, total km  (optional 2-opt)
```

1. **Sorting** puts the most urgent parcels first. This order is what the dispatcher sees, and it is also the order in which parcels are fed into the DP, so the packing plan and the stop list come out in priority order.
2. **Knapsack DP** fills the van with the set of parcels whose total score is highest without exceeding capacity. Parcels not chosen are listed as "deferred to the next trip".
3. The destinations of the chosen parcels (plus the depot) become the **stops**. Several parcels for the same customer give one stop.
4. **Dijkstra** is run once from every stop on the full road graph. This turns the sparse road map into a small complete "stop graph" whose edge weights are true road distances, and remembers the road path of each pair.
5. **Nearest-neighbour TSP** works on that stop graph: start at the depot, always go to the closest unvisited stop, then return. Each leg is expanded back into its road path for the driver.

# 5. Route-planning logic (pseudo code)

```
plan_trip(parcels, graph):
    sorted_parcels = MERGE_SORT(parcels, key = (deadline, -priority))
    best, chosen, table = KNAPSACK_DP(sorted_parcels, capacity)
    stops = [depot] + unique destinations of chosen (in order)
    for s in stops:
        dist[s], prev[s] = DIJKSTRA(graph, s)
    tour = [depot]; current = depot; unvisited = stops - {depot}
    while unvisited not empty:
        next = stop in unvisited with smallest dist[current][stop]
        tour.append(next); unvisited.remove(next); current = next
    tour.append(depot)
    length = sum of dist[tour[i]][tour[i+1]]
    return chosen, tour, length
```

# 6. Suitability of the techniques

* The **parcel list** is the only part that grows into thousands, so it gets the O(n log n) sort.
* **Van capacity** is a small integer (tens to hundreds of kg), so the O(n W) DP is fast in practice and gives the provably best load.
* **Road graphs** are sparse with positive distances, the ideal case for Dijkstra with a heap.
* The **number of stops per trip** is limited by the van, and an exact TSP would be far too slow beyond about 10 stops, so a fast approximation is the right trade-off. Its quality is measured in Phase 4 against brute force on small instances.

# 7. Assumptions

* One van, one trip at a time, a single weight limit (volume is ignored).
* Road distances are symmetric and positive; travel time is proportional to distance.
* All locations are reachable from the depot (the generator guarantees a connected graph).
* Weights are whole kilograms.
