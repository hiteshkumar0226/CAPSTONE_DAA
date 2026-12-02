"""Phase 3a - Customer graph and Dijkstra's shortest paths."""

import heapq

INF = float("inf")


class DeliveryGraph:
    """Undirected weighted graph stored as an adjacency list.

    adj = { node: [(neighbour, distance_km), ...] }
    An adjacency list is used because road networks are sparse
    (E is close to V, not V^2), so it saves memory over a matrix.
    """

    def __init__(self):
        self.adj = {}

    def add_node(self, node):
        self.adj.setdefault(node, [])

    def add_edge(self, u, v, dist):
        self.add_node(u)
        self.add_node(v)
        self.adj[u].append((v, dist))
        self.adj[v].append((u, dist))

    @classmethod
    def from_dict(cls, data):
        g = cls()
        for node in data["nodes"]:
            g.add_node(node)
        for u, v, d in data["edges"]:
            g.add_edge(u, v, d)
        return g

    def num_nodes(self):
        return len(self.adj)

    def num_edges(self):
        return sum(len(n) for n in self.adj.values()) // 2

    def dijkstra(self, source):
        """Return (dist, prev) from source to every node.
        Binary heap version: O((V + E) log V)."""
        dist = {node: INF for node in self.adj}
        prev = {node: None for node in self.adj}
        dist[source] = 0
        heap = [(0, source)]
        visited = set()

        while heap:
            d, u = heapq.heappop(heap)
            if u in visited:
                continue          # stale entry
            visited.add(u)
            for v, w in self.adj[u]:
                nd = d + w
                if nd < dist[v]:
                    dist[v] = nd
                    prev[v] = u
                    heapq.heappush(heap, (nd, v))
        return dist, prev


def build_path(prev, source, target):
    """Rebuild the node sequence source -> target from Dijkstra's prev map."""
    path = []
    node = target
    while node is not None:
        path.append(node)
        if node == source:
            break
        node = prev[node]
    path.reverse()
    if not path or path[0] != source:
        return []                 # unreachable
    return path


def shortest_path_table(graph, stops):
    """Run Dijkstra once from every stop.

    Returns:
      dist_matrix[a][b] - shortest distance between stops a and b
      path_matrix[a][b] - actual road path (list of nodes) for that distance
    """
    dist_matrix, path_matrix = {}, {}
    for s in stops:
        dist, prev = graph.dijkstra(s)
        dist_matrix[s] = {t: dist[t] for t in stops}
        path_matrix[s] = {t: build_path(prev, s, t) for t in stops}
    return dist_matrix, path_matrix
