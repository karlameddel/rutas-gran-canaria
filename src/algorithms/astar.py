"""A* on a directed OSMnx multigraph."""

from heapq import heappush, heappop
from itertools import count
from math import inf
import networkx as nx
from .common import RouteResult, edge_weight, reconstruct_path
from .heuristics import build_heuristic


def astar(G, source, target, weight="length", heuristic=None):
    if source not in G or target not in G:
        raise nx.NodeNotFound("Source or target is not in the graph")
    if heuristic is None:
        heuristic = build_heuristic(G, weight)
    elif isinstance(heuristic, str):
        heuristic = build_heuristic(G, weight, heuristic)
    serial = count()
    queue = [(heuristic(source, target), next(serial), 0.0, source)]
    costs = {source: 0.0}
    parents = {}
    expanded = 0
    while queue:
        _, _, g, u = heappop(queue)
        if g != costs[u]:
            continue
        expanded += 1
        if u == target:
            return RouteResult(reconstruct_path(parents, source, target), g, expanded)
        for v in G.successors(u):
            candidate = g + edge_weight(G, u, v, weight)
            if candidate < costs.get(v, inf):
                costs[v] = candidate
                parents[v] = u
                heappush(
                    queue,
                    (candidate + heuristic(v, target), next(serial), candidate, v),
                )
    return RouteResult([], inf, expanded)
