"""Random dataset generator (used for sample data and for benchmarks)."""

import csv
import json
import math
import random


def generate_graph(num_nodes, seed=0, extra_links=2):
    """Place nodes on a 100x100 km map and connect them like a road network:
    a chain through all nodes (guarantees connectivity) plus links to a few
    nearest neighbours. Edge weight = straight-line distance rounded up."""
    rng = random.Random(seed)
    nodes = ["D"] + [f"C{i}" for i in range(1, num_nodes)]
    coords = {n: (rng.randint(0, 100), rng.randint(0, 100)) for n in nodes}
    coords["D"] = (50, 50)  # depot in the middle of the city

    def dist(a, b):
        (x1, y1), (x2, y2) = coords[a], coords[b]
        return max(1, math.ceil(math.hypot(x1 - x2, y1 - y2)))

    edges = set()
    order = nodes[:]
    rng.shuffle(order)
    for a, b in zip(order, order[1:]):
        edges.add(tuple(sorted((a, b))))
    for a in nodes:
        near = sorted((n for n in nodes if n != a), key=lambda n: dist(a, n))
        for b in near[:extra_links]:
            edges.add(tuple(sorted((a, b))))

    return {
        "depot": "D",
        "nodes": nodes,
        "coords": {n: list(c) for n, c in coords.items()},
        "edges": [[a, b, dist(a, b)] for a, b in sorted(edges)],
    }


def generate_parcels(num_parcels, graph, seed=0, max_weight=9):
    rng = random.Random(seed + 1000)
    customers = [n for n in graph["nodes"] if n != graph["depot"]]
    rows = []
    for i in range(1, num_parcels + 1):
        rows.append({
            "parcel_id": f"P{i:03d}",
            "destination": rng.choice(customers),
            "weight": rng.randint(1, max_weight),
            "priority": rng.randint(1, 5),
            "deadline": rng.choice([2, 4, 6, 8, 12, 24, 48]),
        })
    return rows


def write_dataset(prefix, num_parcels, num_nodes, capacity, seed):
    graph = generate_graph(num_nodes, seed=seed)
    graph["vehicle_capacity"] = capacity
    parcels = generate_parcels(num_parcels, graph, seed=seed)
    with open(prefix + "_graph.json", "w") as f:
        f.write(_pretty_json(graph))
    with open(prefix + "_parcels.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(parcels[0].keys()))
        w.writeheader()
        w.writerows(parcels)
    return graph, parcels


def _pretty_json(graph):
    """JSON with one node / one edge per line so the file is easy to read."""
    lines = ["{"]
    lines.append(f'  "depot": {json.dumps(graph["depot"])},')
    lines.append(f'  "vehicle_capacity": {graph["vehicle_capacity"]},')
    lines.append(f'  "nodes": {json.dumps(graph["nodes"])},')
    coords = [f'    {json.dumps(n)}: {json.dumps(c)}' for n, c in graph["coords"].items()]
    lines.append('  "coords": {\n' + ",\n".join(coords) + "\n  },")
    edges = [f"    {json.dumps(e)}" for e in graph["edges"]]
    lines.append('  "edges": [\n' + ",\n".join(edges) + "\n  ]")
    lines.append("}")
    return "\n".join(lines) + "\n"
