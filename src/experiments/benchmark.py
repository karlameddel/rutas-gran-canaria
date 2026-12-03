"""Run paired, reproducible routing queries and export raw timings."""

import argparse
import csv
import importlib
import math
import random
from pathlib import Path
from time import perf_counter
import networkx as nx
from src.algorithms.astar import astar
from src.algorithms.heuristics import build_heuristic
from src.config import SEED, N_QUERIES, N_BELLMAN_FORD, REPEATS


def run(
    G,
    output,
    n_queries=N_QUERIES,
    repeats=REPEATS,
    weight="length",
    include_classics=False,
):
    rng = random.Random(SEED)
    # Strong connectivity guarantees a route in both directions.
    nodes = sorted(max(nx.strongly_connected_components(G), key=len))
    if len(nodes) < 2:
        raise ValueError("Graph needs two mutually reachable nodes")
    pairs = [tuple(rng.sample(nodes, 2)) for _ in range(n_queries)]
    methods = {}
    for kind in (
        "zero",
        "haversine",
        "alt_random",
        "alt",
        "alt_8",
    ):
        start = perf_counter()
        h = build_heuristic(G, weight, kind)
        prep = perf_counter() - start
        methods["astar_" + kind] = (lambda s, t, h=h: astar(G, s, t, weight, h), prep)
    if include_classics:
        for name in ("dijkstra", "bidirectional", "bellman_ford"):
            fn = getattr(importlib.import_module("src.algorithms." + name), name)
            methods[name] = (lambda s, t, fn=fn: fn(G, s, t, weight), 0.0)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "query",
        "source",
        "target",
        "weight",
        "algorithm",
        "repeat",
        "seconds",
        "expanded",
        "expanded_unit",
        "cost",
        "reference_cost",
        "correct",
        "preprocessing_seconds",
    ]
    with output.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for i, (s, t) in enumerate(pairs):
            reference = nx.shortest_path_length(G, s, t, weight=weight)
            names = list(methods)
            if i >= N_BELLMAN_FORD and "bellman_ford" in names:
                names.remove("bellman_ford")
            for r in range(repeats):
                rng.shuffle(names)
                for name in names:
                    fn, prep = methods[name]
                    start = perf_counter()
                    result = fn(s, t)
                    seconds = perf_counter() - start
                    correct = math.isclose(
                        result.cost, reference, rel_tol=1e-9, abs_tol=1e-6
                    )
                    writer.writerow(
                        dict(
                            query=i,
                            source=s,
                            target=t,
                            weight=weight,
                            algorithm=name,
                            repeat=r,
                            seconds=seconds,
                            expanded=result.expanded,
                            expanded_unit=(
                                "relaxations" if name == "bellman_ford" else "nodes"
                            ),
                            cost=result.cost,
                            reference_cost=reference,
                            correct=correct,
                            preprocessing_seconds=prep,
                        )
                    )
                    if not correct:
                        raise AssertionError(f"{name} returned wrong cost for {s}->{t}")
            f.flush()


def main():
    parser = argparse.ArgumentParser(description="Benchmark routing algorithms")

    parser.add_argument("--queries", type=int, default=N_QUERIES)
    parser.add_argument("--repeats", type=int, default=REPEATS)

    parser.add_argument(
        "--weight",
        choices=["length", "travel_time", "effort"],
        default="length",
    )

    parser.add_argument(
        "--network",
        choices=["drive", "walk", "bike"],
        default="drive",
    )

    parser.add_argument("--graphml", default=None)
    parser.add_argument("--all", action="store_true")

    args = parser.parse_args()

    if args.queries < 1 or args.repeats < 1:
        parser.error("Queries and repeats must be positive")

    if args.graphml:
        import osmnx as ox

        G = ox.load_graphml(
            args.graphml,
            edge_dtypes={
                "effort": float,
                "grade": float,
            },
        )
    else:
        from src.data.graph_loader import load_graph

        G = load_graph(args.network)

    for _, _, data in G.edges(data=True):
        if args.weight not in data:
            parser.error(
                f"Graph does not contain '{args.weight}'. "
                "Prepare the graph with the required weights first."
            )

        value = float(data[args.weight])

        if not math.isfinite(value) or value < 0:
            parser.error(f"Invalid edge weight: {value}")

        data[args.weight] = value

    output = f"results/benchmark_{args.network}_{args.weight}.csv"

    run(
        G,
        output,
        n_queries=args.queries,
        repeats=args.repeats,
        weight=args.weight,
        include_classics=args.all,
    )

    print(f"Results saved to {output}")


if __name__ == "__main__":
    main()
