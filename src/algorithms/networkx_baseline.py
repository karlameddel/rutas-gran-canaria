"""Referencia con NetworkX, con la misma firma que nuestros algoritmos.

NetworkX no informa de los nodos expandidos, así que `expanded` vale -1:
no usar esta función en el benchmark.
"""
from math import inf

import networkx as nx

from .common import RouteResult


def networkx_baseline(G, source, target, weight="length"):
    if source not in G or target not in G:
        raise nx.NodeNotFound("Source or target is not in the graph")
    try:
        cost, path = nx.single_source_dijkstra(G, source, target, weight=weight)
    except nx.NetworkXNoPath:
        return RouteResult([], inf, -1)
    return RouteResult(path, cost, -1)
