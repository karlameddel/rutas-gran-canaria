"""Isócronas: la zona alcanzable desde un punto con un presupuesto de coste.

Es Dijkstra con corte: en lugar de parar al llegar a un destino, expande todo lo que se
puede alcanzar sin pasarse del presupuesto (``radius``). El presupuesto va en las unidades
del peso: metros con ``length``, segundos con ``travel_time`` y metros equivalentes en llano
con ``effort``.
"""
from bisect import bisect_left
from heapq import heappush, heappop
from itertools import count
from math import inf

import networkx as nx

from .common import edge_weight


def dijkstra_reach(G, source, radius, weight="length"):
    """Nodos alcanzables desde ``source`` con coste <= ``radius``: {nodo: coste mínimo}.

    Tiene la misma firma que el ``reach_fn`` de ``analysis.isolation_index``. Sobre
    ``G.reverse(copy=False)`` devuelve los nodos desde los que se llega a ``source``.
    """
    if source not in G:
        raise nx.NodeNotFound("Source is not in the graph")
    if radius < 0:
        raise ValueError("radius must be non-negative")

    serial = count()
    queue = [(0.0, next(serial), source)]
    costs = {source: 0.0}     # mejor coste conocido (solo nodos dentro del presupuesto)
    reached = {}              # nodos ya cerrados: su coste es definitivo

    while queue:
        g, _, u = heappop(queue)
        if g > costs[u]:      # entrada obsoleta
            continue
        reached[u] = g
        for v in G.successors(u):
            candidate = g + edge_weight(G, u, v, weight)
            # El corte: lo que se pasa del presupuesto ni siquiera entra en la cola
            if candidate <= radius and candidate < costs.get(v, inf):
                costs[v] = candidate
                heappush(queue, (candidate, next(serial), v))

    return reached


def isochrones(G, source, radii, weight="length"):
    """Reparte lo alcanzable en bandas, p. ej. a 5, 10 y 15 minutos andando.

    Devuelve {radio: [nodos con radio_anterior < coste <= radio]}. Hace una sola búsqueda,
    con el radio más grande.
    """
    radii = sorted(radii)
    if not radii:
        raise ValueError("At least one radius is required")
    reach = dijkstra_reach(G, source, radii[-1], weight)
    bands = {r: [] for r in radii}
    for node, cost in reach.items():
        bands[radii[bisect_left(radii, cost)]].append(node)
    return bands
