"""Tests de las isócronas (Dijkstra con corte), comparando con NetworkX."""
import random

import networkx as nx
import pandas as pd
import pytest

from src.algorithms.isochrones import dijkstra_reach, isochrones
from tests.test_algorithms import NETWORKS, DATA_DIR, random_graph


def check_reach(G, source, radius, weight):
    """El resultado coincide con NetworkX: mismos nodos y mismos costes."""
    result = dijkstra_reach(G, source, radius, weight)
    expected = nx.single_source_dijkstra_path_length(G, source, cutoff=radius, weight=weight)
    assert set(result) == set(expected), f"{source}, radio {radius}: nodos distintos"
    for node, cost in expected.items():
        assert result[node] == pytest.approx(cost, rel=1e-9, abs=1e-6)
        assert result[node] <= radius


@pytest.fixture
def line_graph():
    """0 -> 1 -> 2 -> 3 (100 m cada tramo), con vuelta 3 -> 0 de 50 m y arista paralela."""
    G = nx.MultiDiGraph()
    for i in range(4):
        G.add_node(i, x=-15.5 + i * 0.001, y=28.1)
    for u, v, length in [(0, 1, 100), (0, 1, 70), (1, 2, 100), (2, 3, 100), (3, 0, 50)]:
        G.add_edge(u, v, length=length, travel_time=length / 10)
    return G


def test_cutoff_is_inclusive(line_graph):
    # 0->1 (70, por la paralela), 1->2 (170): con radio 170 entra el 2 justo en el límite
    assert dijkstra_reach(line_graph, 0, 170) == {0: 0.0, 1: 70.0, 2: 170.0}
    assert dijkstra_reach(line_graph, 0, 169.9) == {0: 0.0, 1: 70.0}


def test_radius_zero_only_reaches_the_source(line_graph):
    assert dijkstra_reach(line_graph, 2, 0) == {2: 0.0}


def test_reverse_view_gives_nodes_that_reach_the_source(line_graph):
    # ¿Desde dónde se llega a 0 con 160 m? Desde 3 (50 m) y desde 2 (150 m)
    back = dijkstra_reach(line_graph.reverse(copy=False), 0, 160)
    assert back == {0: 0.0, 3: 50.0, 2: 150.0}


def test_invalid_inputs(line_graph):
    with pytest.raises(nx.NodeNotFound):
        dijkstra_reach(line_graph, 99, 100)
    with pytest.raises(ValueError):
        dijkstra_reach(line_graph, 0, -1)


@pytest.mark.parametrize("weight, radii", [("length", (300, 1000, 3000)),
                                           ("travel_time", (30, 100, 300))])
@pytest.mark.parametrize("seed", range(5))
@pytest.mark.parametrize("reverse", [False, True], ids=["ida", "vuelta"])
def test_random_graphs(seed, weight, radii, reverse):
    """5 grafos aleatorios x 20 orígenes x 3 radios, en los dos sentidos."""
    G = random_graph(seed)
    if reverse:
        G = G.reverse(copy=False)
    rng = random.Random(seed)
    for source in rng.sample(list(G), 20):
        for radius in radii:
            check_reach(G, source, radius, weight)


def test_isochrone_bands_partition_the_reachable_set():
    G = random_graph(0)
    radii = [1500, 500, 1000]                       # desordenados a propósito
    bands = isochrones(G, 0, radii, "length")
    reach = dijkstra_reach(G, 0, 1500, "length")
    assert sorted(bands) == [500, 1000, 1500]
    assert sorted(n for nodes in bands.values() for n in nodes) == sorted(reach)
    lower = 0
    for r in sorted(bands):
        assert all((lower < reach[n] or reach[n] == 0) and reach[n] <= r for n in bands[r])
        lower = r


def test_same_isolation_index_as_networkx():
    """Con dijkstra_reach, el análisis de Karla da exactamente lo mismo que con NetworkX."""
    from src.experiments.analysis import isolation_index

    G = random_graph(1)
    rng = random.Random(1)
    for _, _, d in G.edges(data=True):
        d["effort"] = d["length"] * rng.uniform(0.4, 3.0)
    default = isolation_index(G, radius=1500, n_origins=30, seed=1, min_reach=1)
    ours = isolation_index(G, radius=1500, n_origins=30, seed=1, min_reach=1,
                           reach_fn=dijkstra_reach)
    pd.testing.assert_frame_equal(default, ours)


@pytest.fixture(scope="module", params=NETWORKS)
def real_graph(request):
    path = DATA_DIR / f"gran_canaria_{request.param}.graphml"
    if not path.exists():
        pytest.skip(f"Falta data/{path.name}")
    import osmnx as ox
    return ox.load_graphml(path)


@pytest.mark.real_graph
@pytest.mark.parametrize("weight, radius", [("length", 1500), ("travel_time", 300)])
def test_real_graph(real_graph, weight, radius):
    """10 orígenes en cada red real: 1,5 km y 5 minutos."""
    rng = random.Random(42)
    for source in rng.sample(sorted(real_graph), 10):
        check_reach(real_graph, source, radius, weight)
