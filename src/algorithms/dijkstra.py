"""Algoritmo de Dijkstra sobre el MultiDiGraph de OSMnx."""
from heapq import heappush, heappop
from itertools import count
from math import inf

import networkx as nx

from .common import RouteResult, edge_weight, reconstruct_path


def dijkstra(G, source, target, weight="length"):
    """Camino mínimo de source a target con pesos no negativos.

    Se para en cuanto saca el destino de la cola. `expanded` cuenta los nodos
    sacados de la cola (incluido el destino); las entradas obsoletas no cuentan.
    """
    if source not in G or target not in G:
        raise nx.NodeNotFound("Source or target is not in the graph")

    serial = count()                       # desempata en la cola sin comparar nodos
    queue = [(0.0, next(serial), source)]  # (coste acumulado, desempate, nodo)
    costs = {source: 0.0}                  # mejor coste conocido hasta cada nodo
    parents = {}
    expanded = 0

    while queue:
        g, _, u = heappop(queue)
        if g > costs[u]:                   # entrada obsoleta: ya se encontró algo mejor
            continue
        expanded += 1
        if u == target:
            return RouteResult(reconstruct_path(parents, source, target), g, expanded)
        for v in G.successors(u):
            candidate = g + edge_weight(G, u, v, weight)
            if candidate < costs.get(v, inf):
                costs[v] = candidate
                parents[v] = u
                heappush(queue, (candidate, next(serial), v))

    return RouteResult([], inf, expanded)
