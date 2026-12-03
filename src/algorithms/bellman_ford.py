"""Algoritmo de Bellman-Ford sobre el MultiDiGraph de OSMnx.

A diferencia de Dijkstra, admite pesos negativos: en vez de cerrar los nodos de uno en
uno, recorre TODAS las aristas en rondas sucesivas y relaja las que mejoran algún coste.
Tras |V| - 1 rondas los costes son óptimos, salvo que haya un ciclo de coste negativo
alcanzable (entonces no existe camino mínimo y se lanza ``nx.NetworkXUnbounded``).

En nuestras redes todos los pesos son >= 0, así que Bellman-Ford da lo mismo que Dijkstra
pero haciendo mucho más trabajo: sirve como referencia de coste en el benchmark.
"""
from math import inf

import networkx as nx

from .common import RouteResult, edge_weight, reconstruct_path


def bellman_ford(G, source, target, weight="length"):
    """Camino mínimo de source a target (admite pesos negativos sin ciclos negativos).

    Para en cuanto una ronda completa no cambia ningún coste. `expanded` cuenta las
    relajaciones, es decir, las aristas examinadas (|E| por ronda): no es comparable con
    los nodos expandidos de Dijkstra y A*.

    Si hay un ciclo negativo alcanzable desde source se lanza ``nx.NetworkXUnbounded``
    aunque el ciclo no afecte a target, también con source == target. NetworkX hace lo
    mismo salvo en ese último caso, en el que devuelve 0 sin mirar los ciclos.
    """
    if source not in G or target not in G:
        raise nx.NodeNotFound("Source or target is not in the graph")

    # Una arista por par (u, v): la más barata entre las paralelas
    edges = [(u, v, edge_weight(G, u, v, weight)) for u in G for v in G.successors(u)]

    costs = {source: 0.0}
    parents = {}
    relaxations = 0

    for _ in range(len(G) - 1):
        changed = False
        for u, v, w in edges:
            relaxations += 1
            cost_u = costs.get(u)
            if cost_u is None:          # u todavía no es alcanzable
                continue
            if cost_u + w < costs.get(v, inf):
                costs[v] = cost_u + w
                parents[v] = u
                changed = True
        if not changed:                 # ronda sin cambios: ya son óptimos
            break
    else:
        # Se hicieron las |V| - 1 rondas y aún cambiaba algo: ¿hay un ciclo negativo?
        for u, v, w in edges:
            if u in costs and costs[u] + w < costs.get(v, inf):
                raise nx.NetworkXUnbounded("Negative cost cycle detected")

    if target not in costs:
        return RouteResult([], inf, relaxations)
    return RouteResult(reconstruct_path(parents, source, target), costs[target], relaxations)