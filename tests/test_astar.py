import math
import random
import networkx as nx
import pytest
from src.algorithms.astar import astar
from src.algorithms.heuristics import build_heuristic
from src.multicriteria.pareto import pareto_sweep


@pytest.fixture
def graph():
    G = nx.MultiDiGraph()
    for i in range(6):
        G.add_node(i, x=-15.5 + i * 0.001, y=28.1)
    for u, v, d, e in [
        (0, 1, 100, 300),
        (0, 1, 150, 90),
        (1, 2, 100, 100),
        (0, 2, 250, 100),
        (2, 3, 200, 200),
        (3, 0, 500, 500),
        (4, 5, 100, 100),
    ]:
        G.add_edge(u, v, length=d, effort=e, travel_time=d / 10)
    return G


@pytest.mark.parametrize(
    "kind",
    [
        "zero",
        "haversine",
        "alt_random",
        "alt",
        "alt_8",
    ],
)
@pytest.mark.parametrize("weight", ["length", "travel_time", "effort"])
def test_astar(graph, kind, weight):
    h = build_heuristic(graph, weight, kind)
    for s in graph:
        for t in graph:
            result = astar(graph, s, t, weight, h)
            if nx.has_path(graph, s, t):
                expected = nx.shortest_path_length(graph, s, t, weight=weight)
                assert result.cost == pytest.approx(expected)
                assert h(s, t) <= expected + 1e-8
                assert result.path[0] == s and result.path[-1] == t
                assert sum(
                    min(d[weight] for d in graph[u][v].values())
                    for u, v in zip(result.path, result.path[1:])
                ) == pytest.approx(expected)
            else:
                assert not result.found and result.path == []


def test_pareto(graph):
    rows = pareto_sweep(graph, 0, 2)
    assert rows[0]["distance"] == 200
    assert min(r["effort"] for r in rows) == 100
    for r in rows:
        assert r["distance"] == sum(graph[u][v][k]["length"] for u, v, k in r["edges"])
        assert r["effort"] == sum(graph[u][v][k]["effort"] for u, v, k in r["edges"])


def test_benchmark(graph, tmp_path):
    import csv
    from src.experiments.benchmark import run

    path = tmp_path / "benchmark.csv"
    run(graph, path, n_queries=5, repeats=2)
    with path.open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 50
    assert all(r["correct"] == "True" for r in rows)
    assert {r["algorithm"] for r in rows} == {
        "astar_zero",
        "astar_haversine",
        "astar_alt_random",
        "astar_alt",
        "astar_alt_8",
    }
