"""Arnés común: compara cada algoritmo con NetworkX.

Para probar un algoritmo nuevo basta con añadirlo a ALGORITHMS.
Los tests sobre el grafo real se saltan si no está descargado en data/.
"""
import random
from pathlib import Path

import networkx as nx
import pytest

from src.algorithms.bellman_ford import bellman_ford
from src.algorithms.bidirectional import bidirectional
from src.algorithms.dijkstra import dijkstra
from src.algorithms.networkx_baseline import networkx_baseline

ALGORITHMS = {
    "dijkstra": dijkstra,
    "networkx_baseline": networkx_baseline,
    "bidirectional": bidirectional,
    "bellman_ford": bellman_ford,
}

WEIGHTS = ["length", "travel_time"]
DATA_DIR = Path(__file__).resolve().parents[1] / "data"
NETWORKS = ["drive", "walk", "bike"]

algorithms = pytest.mark.parametrize("algorithm", ALGORITHMS.values(), ids=ALGORITHMS.keys())
weights = pytest.mark.parametrize("weight", WEIGHTS)


# ---------------------------------------------------------------- utilidades

def check_route(G, algorithm, s, t, weight):
    """Comprueba que el resultado del algoritmo coincide con NetworkX."""
    result = algorithm(G, s, t, weight)
    try:
        expected = nx.shortest_path_length(G, s, t, weight=weight)
    except nx.NetworkXNoPath:
        assert not result.found, f"{s}->{t}: no hay camino pero devuelve coste {result.cost}"
        assert result.path == []
        return

    assert result.found, f"{s}->{t}: hay camino pero no lo encuentra"
    assert result.cost == pytest.approx(expected, rel=1e-9, abs=1e-6), f"{s}->{t}: coste incorrecto"
    assert result.path[0] == s and result.path[-1] == t

    # El camino devuelto debe existir y costar lo que dice el algoritmo
    path_cost = 0.0
    for u, v in zip(result.path, result.path[1:]):
        assert G.has_edge(u, v), f"el camino usa una arista que no existe: {u}->{v}"
        path_cost += min(d[weight] for d in G[u][v].values())
    assert path_cost == pytest.approx(result.cost, rel=1e-9, abs=1e-6)


def random_graph(seed, n=60, p=0.06):
    """Grafo dirigido aleatorio con aristas paralelas y alguna de peso 0, como en OSM."""
    rng = random.Random(seed)
    G = nx.MultiDiGraph()
    for i in range(n):
        G.add_node(i, x=-15.6 + rng.random() * 0.3, y=27.8 + rng.random() * 0.3)
    for u in range(n):
        for v in range(n):
            if u != v and rng.random() < p:
                for _ in range(rng.choice([1, 1, 1, 2])):
                    length = 0.0 if rng.random() < 0.02 else rng.uniform(10, 1000)
                    G.add_edge(u, v, length=length, travel_time=length / rng.uniform(5, 30))
    return G


# ---------------------------------------------------------------- grafos de prueba

@pytest.fixture
def toy_graph():
    """Grafo pequeño con aristas paralelas, sentido único y un nodo inalcanzable."""
    G = nx.MultiDiGraph()
    for i in range(6):
        G.add_node(i, x=-15.5 + i * 0.001, y=28.1)
    for u, v, length in [
        (0, 1, 100), (0, 1, 60),   # aristas paralelas: debe usar la de 60
        (1, 2, 100),
        (0, 2, 250),
        (2, 3, 200),
        (3, 0, 500),               # vuelta: el resto son de sentido único
        (4, 5, 100),               # 4 y 5 no se alcanzan desde 0..3
    ]:
        G.add_edge(u, v, length=length, travel_time=length / 10)
    return G


@pytest.fixture(scope="module", params=NETWORKS)
def real_graph(request):
    """Red real de Gran Canaria: drive, walk y bike (se salta la que no esté descargada)."""
    path = DATA_DIR / f"gran_canaria_{request.param}.graphml"
    if not path.exists():
        pytest.skip(f"Falta data/{path.name} (ejecutad load_graph('{request.param}') antes)")
    import osmnx as ox
    G = ox.load_graphml(path)
    nodes = sorted(max(nx.strongly_connected_components(G), key=len))
    return request.param, G, nodes


# ---------------------------------------------------------------- tests

@algorithms
@weights
def test_toy_graph_all_pairs(toy_graph, algorithm, weight):
    for s in toy_graph:
        for t in toy_graph:
            check_route(toy_graph, algorithm, s, t, weight)


@algorithms
def test_uses_cheapest_parallel_edge(toy_graph, algorithm):
    assert algorithm(toy_graph, 0, 2, "length").cost == pytest.approx(160)


@algorithms
def test_source_equals_target(toy_graph, algorithm):
    result = algorithm(toy_graph, 2, 2, "length")
    assert result.path == [2] and result.cost == 0


@algorithms
def test_missing_node_raises(toy_graph, algorithm):
    with pytest.raises(nx.NodeNotFound):
        algorithm(toy_graph, 0, 999, "length")


@algorithms
@weights
@pytest.mark.parametrize("seed", range(5))
def test_random_graphs(algorithm, weight, seed):
    """5 grafos aleatorios x 100 pares = 500 consultas por algoritmo y peso."""
    G = random_graph(seed)
    rng = random.Random(seed)
    for _ in range(100):
        s, t = rng.sample(list(G), 2)
        check_route(G, algorithm, s, t, weight)


@pytest.mark.real_graph
@algorithms
@weights
def test_real_graph(real_graph, algorithm, weight):
    """30 consultas aleatorias sobre cada red real (Bellman-Ford: 3, y solo en drive)."""
    network, G, nodes = real_graph
    n_queries = 30
    if algorithm is bellman_ford:
        # Tarda 1-4 s por consulta en drive y hasta 1 min en walk: pocas consultas, solo drive
        if network != "drive":
            pytest.skip("Bellman-Ford en walk/bike tarda demasiado (hasta 1 min por consulta)")
        n_queries = 3
    rng = random.Random(42)
    for _ in range(n_queries):
        s, t = rng.sample(nodes, 2)
        check_route(G, algorithm, s, t, weight)
