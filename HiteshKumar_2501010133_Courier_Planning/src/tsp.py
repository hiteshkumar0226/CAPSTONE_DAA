"""Phase 3b - Overall route with the nearest-neighbour TSP heuristic.

Start at the depot, always drive to the closest unvisited stop
(closeness = Dijkstra shortest distance), then return to the depot.
Time O(k^2) for k stops. It is an approximation: no constant-factor
guarantee in general, but usually within ~25% of optimal on road-like data.
"""

from itertools import permutations


def nearest_neighbor_tour(dist_matrix, depot, stops):
    unvisited = [s for s in stops if s != depot]
    tour = [depot]
    current = depot
    while unvisited:
        nxt = min(unvisited, key=lambda s: dist_matrix[current][s])
        tour.append(nxt)
        unvisited.remove(nxt)
        current = nxt
    tour.append(depot)
    return tour


def tour_length(dist_matrix, tour):
    return sum(dist_matrix[tour[i]][tour[i + 1]] for i in range(len(tour) - 1))


def two_opt(dist_matrix, tour):
    """Optional improvement step (Phase 4 optimisation): keep reversing
    segments while that makes the tour shorter."""
    best = list(tour)
    improved = True
    while improved:
        improved = False
        for i in range(1, len(best) - 2):
            for j in range(i + 1, len(best) - 1):
                a, b = best[i - 1], best[i]
                c, d = best[j], best[j + 1]
                delta = (dist_matrix[a][c] + dist_matrix[b][d]
                         - dist_matrix[a][b] - dist_matrix[c][d])
                if delta < -1e-9:
                    best[i:j + 1] = reversed(best[i:j + 1])
                    improved = True
    return best


def brute_force_tour(dist_matrix, depot, stops):
    """Exact answer by trying every order. Only for <= 9 stops (testing)."""
    others = [s for s in stops if s != depot]
    best_tour, best_len = None, float("inf")
    for perm in permutations(others):
        tour = [depot, *perm, depot]
        length = tour_length(dist_matrix, tour)
        if length < best_len:
            best_tour, best_len = tour, length
    return best_tour, best_len


def expand_route(tour, path_matrix):
    """Turn the stop sequence into the full road-level node sequence."""
    full = [tour[0]]
    for i in range(len(tour) - 1):
        leg = path_matrix[tour[i]][tour[i + 1]]
        full.extend(leg[1:])
    return full
