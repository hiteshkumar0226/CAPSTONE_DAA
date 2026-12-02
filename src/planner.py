"""Integration layer: runs the full courier-planning pipeline.

  parcels --(merge sort)--> prioritised list
          --(0/1 knapsack DP)--> parcels loaded for this trip
          --(Dijkstra from each stop)--> shortest-distance matrix
          --(nearest-neighbour TSP)--> ordered delivery route
"""

import time

from .graph import DeliveryGraph, shortest_path_table
from .knapsack import knapsack_01, greedy_by_ratio
from .sorting import prioritize_parcels
from .tsp import (nearest_neighbor_tour, tour_length, two_opt,
                  brute_force_tour, expand_route)


class PlanResult:
    pass


def plan_trip(parcels, graph_data, use_two_opt=False):
    r = PlanResult()
    r.timings = {}
    depot = graph_data["depot"]
    capacity = graph_data["vehicle_capacity"]

    # Step 1 - prioritise
    t0 = time.perf_counter()
    r.sorted_parcels = prioritize_parcels(parcels)
    r.timings["Sorting (merge sort)"] = time.perf_counter() - t0

    # Step 2 - choose parcels for this trip
    t0 = time.perf_counter()
    r.best_score, r.chosen, r.dp = knapsack_01(r.sorted_parcels, capacity)
    r.timings["Knapsack DP"] = time.perf_counter() - t0
    chosen_ids = {p.parcel_id for p in r.chosen}
    r.deferred = [p for p in r.sorted_parcels if p.parcel_id not in chosen_ids]
    r.greedy_score, r.greedy_chosen = greedy_by_ratio(r.sorted_parcels, capacity)

    # Step 3 - graph + Dijkstra between every pair of stops
    t0 = time.perf_counter()
    r.graph = DeliveryGraph.from_dict(graph_data)
    r.stops = [depot]
    for p in r.chosen:                     # keep priority order, no duplicates
        if p.destination not in r.stops:
            r.stops.append(p.destination)
    r.dist_matrix, r.path_matrix = shortest_path_table(r.graph, r.stops)
    r.timings["Dijkstra (all stops)"] = time.perf_counter() - t0

    # Step 4 - nearest-neighbour route
    t0 = time.perf_counter()
    r.tour = nearest_neighbor_tour(r.dist_matrix, depot, r.stops)
    r.route_length = tour_length(r.dist_matrix, r.tour)
    r.timings["NN-TSP route"] = time.perf_counter() - t0

    if use_two_opt:
        t0 = time.perf_counter()
        r.tour_2opt = two_opt(r.dist_matrix, r.tour)
        r.length_2opt = tour_length(r.dist_matrix, r.tour_2opt)
        r.timings["2-opt improvement"] = time.perf_counter() - t0
    else:
        r.tour_2opt, r.length_2opt = None, None

    r.optimal_tour, r.optimal_length = None, None
    if len(r.stops) <= 9:
        r.optimal_tour, r.optimal_length = brute_force_tour(r.dist_matrix, depot, r.stops)

    r.full_route = expand_route(r.tour, r.path_matrix)
    return r
