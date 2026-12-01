"""Dijkstra bidireccional sobre el MultiDiGraph de OSMnx.

Dos búsquedas a la vez: una hacia delante desde el origen (por las aristas salientes) y
otra hacia atrás desde el destino (por las aristas entrantes). Cada vez que una arista
conecta las dos búsquedas se tiene un camino candidato; ``best`` guarda el mejor.

Criterio de parada: cuando la suma de las claves mínimas de las dos colas es >= ``best``,
ningún camino sin descubrir puede ser mejor, así que ``best`` es el óptimo.
"""
from heapq import heappush, heappop
from itertools import count
from math import inf

import networkx as nx

from .common import RouteResult, edge_weight, reconstruct_path


def _drop_stale(queue, costs):
    """Quita de la cima de la cola las entradas obsoletas (ya hay un coste mejor)."""
    while queue and queue[0][0] > costs[queue[0][2]]:
        heappop(queue)


def bidirectional(G, source, target, weight="length"):
    """Camino mínimo de source a target con pesos no negativos.

    `expanded` cuenta los nodos sacados de cualquiera de las dos colas (sin entradas
    obsoletas). Un nodo expandido por las dos búsquedas cuenta dos veces, porque es
    trabajo hecho dos veces.
    """
    if source not in G or target not in G:
        raise nx.NodeNotFound("Source or target is not in the graph")
    if source == target:
        return RouteResult([source], 0.0, 1)   # como Dijkstra: se "expande" el origen

    serial = count()
    # Índice 0: búsqueda hacia delante (desde source). Índice 1: hacia atrás (desde target).
    costs = ({source: 0.0}, {target: 0.0})
    parents = ({}, {})  # delante: nodo -> anterior; atrás: nodo -> siguiente hacia target
    queues = ([(0.0, next(serial), source)], [(0.0, next(serial), target)])

    best = inf          # coste del mejor camino encontrado
    meeting = None      # arista (a, b) que une las dos búsquedas en ese camino
    expanded = 0

    while True:
        _drop_stale(queues[0], costs[0])
        _drop_stale(queues[1], costs[1])
        if not queues[0] or not queues[1]:
            break
        if queues[0][0][0] + queues[1][0][0] >= best:
            break

        # Avanza el lado con la cola más pequeña (la frontera más barata de ampliar).
        # Solo afecta a la eficiencia, no al resultado: en la red real expande ~20 % menos
        # nodos que elegir el lado con la clave mínima más pequeña.
        side = 0 if len(queues[0]) <= len(queues[1]) else 1
        g, _, u = heappop(queues[side])
        expanded += 1

        own, other = costs[side], costs[1 - side]
        if side == 0:
            neighbours = ((v, edge_weight(G, u, v, weight)) for v in G.successors(u))
        else:
            neighbours = ((v, edge_weight(G, v, u, weight)) for v in G.predecessors(u))

        for v, w in neighbours:
            candidate = g + w
            if candidate < own.get(v, inf):
                own[v] = candidate
                parents[side][v] = u
                heappush(queues[side], (candidate, next(serial), v))
            # ¿La arista conecta con la otra búsqueda? Entonces hay un camino candidato
            if v in other and g + w + other[v] < best:
                best = g + w + other[v]
                meeting = (u, v) if side == 0 else (v, u)

    if meeting is None:
        return RouteResult([], inf, expanded)

    a, b = meeting                                   # arista a -> b
    path = reconstruct_path(parents[0], source, a)   # source ... a
    node = b
    path.append(node)
    while node != target:                            # b ... target
        node = parents[1][node]
        path.append(node)
    return RouteResult(path, best, expanded)
