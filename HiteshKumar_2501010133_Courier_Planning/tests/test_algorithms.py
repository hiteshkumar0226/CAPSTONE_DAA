"""Correctness tests. Run:  python -m unittest discover -s tests -v"""

import random
import unittest
from itertools import combinations

from src.models import Parcel
from src.sorting import merge_sort, insertion_sort, quick_sort, priority_key
from src.knapsack import knapsack_01, knapsack_value_only, greedy_by_ratio
from src.graph import DeliveryGraph, shortest_path_table, INF
from src.tsp import nearest_neighbor_tour, tour_length, two_opt, brute_force_tour
from src.datagen import generate_graph, generate_parcels


def random_parcels(n, seed):
    g = generate_graph(10, seed=seed)
    return [Parcel(**r) for r in generate_parcels(n, g, seed=seed)]


class TestSorting(unittest.TestCase):
    def test_matches_builtin_sorted(self):
        for seed in range(20):
            ps = random_parcels(random.Random(seed).randint(0, 80), seed)
            expected = sorted(ps, key=priority_key)        # Python's sort is stable too
            self.assertEqual(merge_sort(ps, key=priority_key), expected)
            self.assertEqual(insertion_sort(ps, key=priority_key), expected)
            self.assertEqual([priority_key(p) for p in quick_sort(ps, key=priority_key)],
                             [priority_key(p) for p in expected])

    def test_merge_sort_is_stable(self):
        ps = [Parcel(f"P{i}", "C1", 1, 3, 4) for i in range(10)]
        self.assertEqual([p.parcel_id for p in merge_sort(ps, key=priority_key)],
                         [f"P{i}" for i in range(10)])

    def test_order_rule(self):
        a = Parcel("A", "C1", 1, 1, 2)    # earliest deadline
        b = Parcel("B", "C1", 1, 5, 6)    # same deadline as C but higher priority
        c = Parcel("C", "C1", 1, 2, 6)
        self.assertEqual([p.parcel_id for p in merge_sort([c, b, a], key=priority_key)],
                         ["A", "B", "C"])


class TestKnapsack(unittest.TestCase):
    def brute(self, ps, cap):
        best = 0
        for r in range(len(ps) + 1):
            for combo in combinations(ps, r):
                if sum(p.weight for p in combo) <= cap:
                    best = max(best, sum(p.score() for p in combo))
        return best

    def test_against_brute_force(self):
        for seed in range(25):
            rng = random.Random(seed)
            ps = random_parcels(rng.randint(1, 12), seed)
            cap = rng.randint(0, 30)
            best, chosen, _ = knapsack_01(ps, cap)
            self.assertEqual(best, self.brute(ps, cap))
            self.assertLessEqual(sum(p.weight for p in chosen), cap)
            self.assertEqual(sum(p.score() for p in chosen), best)
            self.assertEqual(knapsack_value_only(ps, cap), best)
            self.assertLessEqual(greedy_by_ratio(ps, cap)[0], best)

    def test_empty_and_zero_capacity(self):
        self.assertEqual(knapsack_01([], 10)[0], 0)
        self.assertEqual(knapsack_01(random_parcels(5, 1), 0)[0], 0)


class TestDijkstra(unittest.TestCase):
    def floyd(self, data):
        nodes = data["nodes"]
        d = {a: {b: (0 if a == b else INF) for b in nodes} for a in nodes}
        for u, v, w in data["edges"]:
            d[u][v] = min(d[u][v], w)
            d[v][u] = min(d[v][u], w)
        for k in nodes:
            for i in nodes:
                for j in nodes:
                    if d[i][k] + d[k][j] < d[i][j]:
                        d[i][j] = d[i][k] + d[k][j]
        return d

    def test_against_floyd_warshall(self):
        for seed in range(10):
            data = generate_graph(25, seed=seed)
            g = DeliveryGraph.from_dict(data)
            ref = self.floyd(data)
            dist, path = shortest_path_table(g, data["nodes"])
            weights = {}
            for u, v, w in data["edges"]:
                weights[(u, v)] = weights[(v, u)] = w
            for a in data["nodes"]:
                for b in data["nodes"]:
                    self.assertEqual(dist[a][b], ref[a][b])
                    p = path[a][b]
                    self.assertEqual(p[0], a)
                    self.assertEqual(p[-1], b)
                    self.assertEqual(sum(weights[(p[i], p[i + 1])] for i in range(len(p) - 1)),
                                     dist[a][b])

    def test_unreachable(self):
        g = DeliveryGraph()
        g.add_edge("A", "B", 3)
        g.add_node("Z")
        dist, _ = g.dijkstra("A")
        self.assertEqual(dist["Z"], INF)


class TestTSP(unittest.TestCase):
    def test_tour_valid_and_bounded_by_optimum(self):
        for seed in range(10):
            data = generate_graph(9, seed=seed)
            g = DeliveryGraph.from_dict(data)
            stops = data["nodes"]
            dist, _ = shortest_path_table(g, stops)
            tour = nearest_neighbor_tour(dist, "D", stops)
            self.assertEqual(tour[0], "D")
            self.assertEqual(tour[-1], "D")
            self.assertEqual(sorted(tour[:-1]), sorted(stops))
            _, opt = brute_force_tour(dist, "D", stops)
            nn = tour_length(dist, tour)
            improved = tour_length(dist, two_opt(dist, tour))
            self.assertGreaterEqual(nn, opt)
            self.assertLessEqual(improved, nn)
            self.assertGreaterEqual(improved, opt)


if __name__ == "__main__":
    unittest.main()
