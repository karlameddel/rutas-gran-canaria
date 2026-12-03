"""Tests propios de Bellman-Ford: pesos negativos, ciclos negativos y parada temprana.

Lo básico (mismo resultado que NetworkX con pesos >= 0) ya lo cubre el arnés común
de tests/test_algorithms.py.
"""
import random

import networkx as nx
import pytest

from src.algorithms.bellman_ford import bellman_ford
from src.algorithms.dijkstra import dijkstra


def graph_from(edges):
    G = nx.MultiDiGraph()
    for u, v, w in edges:
        G.add_edge(u, v, length=w)
    return G


def test_negative_edge_without_negative_cycle():
    # s -> a cuesta 1 directo, pero s -> b -> a cuesta 2 - 2 = 0
    G = graph_from([("s", "a", 1), ("s", "b", 2), ("b", "a", -2)])
    result = bellman_ford(G, "s", "a")
    assert result.cost == 0
    assert result.path == ["s", "b", "a"]


def test_dijkstra_is_wrong_with_negative_edges():
    """Por qué existe Bellman-Ford: Dijkstra cierra 'a' con coste 1 antes de ver la arista
    negativa b -> a, y ya no lo corrige."""
    G = graph_from([("s", "a", 1), ("s", "b", 2), ("b", "a", -2)])
    assert dijkstra(G, "s", "a").cost == 1          # incorrecto
    assert bellman_ford(G, "s", "a").cost == 0      # correcto


def test_negative_cycle_raises():
    # a -> b -> c -> a suma 1 + 1 - 3 = -1: se puede dar vueltas y bajar sin fin
    G = graph_from([("s", "a", 1), ("a", "b", 1), ("b", "c", 1), ("c", "a", -3), ("c", "t", 1)])
    with pytest.raises(nx.NetworkXUnbounded):
        bellman_ford(G, "s", "t")

def test_negative_cycle_raises_even_if_source_is_target():
    """NetworkX devuelve 0 cuando source == target sin buscar ciclos; nosotros somos
    coherentes con el caso general y lanzamos la excepción."""
    G = graph_from([("s", "a", 1), ("a", "b", -2), ("b", "a", 1)])
    assert nx.bellman_ford_path_length(G, "s", "s", weight="length") == 0
    with pytest.raises(nx.NetworkXUnbounded):
        bellman_ford(G, "s", "s")


def test_unreachable_negative_cycle_is_ignored():
    # El ciclo negativo x <-> y no se alcanza desde s, así que no afecta
    G = graph_from([("s", "t", 5), ("x", "y", -1), ("y", "x", -1)])
    assert bellman_ford(G, "s", "t").cost == 5


@pytest.mark.parametrize("seed", range(5))
def test_random_dags_with_negative_weights(seed):
    """Grafos sin ciclos (aristas solo de i a j > i) con un 30 % de pesos negativos."""
    rng = random.Random(seed)
    G = nx.MultiDiGraph()
    G.add_nodes_from(range(40))
    for i in range(40):
        for j in range(i + 1, 40):
            if rng.random() < 0.15:
                G.add_edge(i, j, length=rng.uniform(-50, 100) if rng.random() < 0.3 else rng.uniform(0, 100))
    for _ in range(100):
        s, t = sorted(rng.sample(range(40), 2))
        result = bellman_ford(G, s, t)
        try:
            expected = nx.bellman_ford_path_length(G, s, t, weight="length")
        except nx.NetworkXNoPath:
            assert not result.found
            continue
        assert result.cost == pytest.approx(expected)
        path_cost = sum(min(d["length"] for d in G[u][v].values())
                        for u, v in zip(result.path, result.path[1:]))
        assert path_cost == pytest.approx(expected)


def test_stops_early_and_counts_relaxations():
    """En una cadena 0 -> 1 -> ... -> 9 recorrida en orden basta una ronda para tener los
    costes y otra para comprobar que no cambian: 2 rondas x 9 aristas, no 9 x 9."""
    G = graph_from([(i, i + 1, 1) for i in range(9)])
    result = bellman_ford(G, 0, 9)
    assert result.cost == 9
    assert result.expanded == 2 * 9