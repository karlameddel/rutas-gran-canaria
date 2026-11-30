"""Weighted-sum approximation of the distance-effort Pareto front.

Alpha convention:
    alpha = 1: distance minimisation.
    alpha = 0: effort minimisation.

The weighted-sum method can recover supported efficient
solutions, but may miss unsupported non-dominated solutions
in discrete optimisation problems.

A finite sweep of alpha values may also miss some supported
solutions. Therefore, the resulting front is an approximation.
"""

from math import isfinite
from src.algorithms.astar import astar


def pareto_sweep(G, source, target, steps=21):
    if steps < 2:
        raise ValueError("At least two weights are required")
    # Copy to avoid changing the input graph.
    H = G.copy()
    for _, _, d in H.edges(data=True):
        for key in ("length", "effort"):
            if not isfinite(d[key]) or d[key] < 0:
                raise ValueError(f"Invalid {key}")
    shortest = astar(H, source, target, "length", "zero")
    easiest = astar(H, source, target, "effort", "zero")
    if not shortest.found or not easiest.found:
        return []
    distance_scale = shortest.cost or 1.0
    effort_scale = easiest.cost or 1.0
    candidates = {}
    for i in range(steps):
        alpha = i / (steps - 1)
        for _, _, d in H.edges(data=True):
            d["_combined"] = (
                alpha * d["length"] / distance_scale
                + (1 - alpha) * d["effort"] / effort_scale
            )
        result = astar(H, source, target, "_combined", "zero")
        edges = []
        for u, v in zip(result.path, result.path[1:]):
            key = min(H[u][v], key=lambda k: H[u][v][k]["_combined"])
            edges.append((u, v, key))
        distance = sum(H[u][v][k]["length"] for u, v, k in edges)
        effort = sum(H[u][v][k]["effort"] for u, v, k in edges)
        candidates[tuple(edges)] = dict(
            alpha=alpha, distance=distance, effort=effort, path=result.path, edges=edges
        )
    rows = list(candidates.values())
    return sorted(
        [
            a
            for a in rows
            if not any(
                b["distance"] <= a["distance"]
                and b["effort"] <= a["effort"]
                and (b["distance"] < a["distance"] or b["effort"] < a["effort"])
                for b in rows
            )
        ],
        key=lambda a: a["distance"],
    )


def main():
    import argparse
    import csv
    import json
    from pathlib import Path
    import osmnx as ox

    p = argparse.ArgumentParser(
        description="Sweep distance/effort weights on an enriched graph"
    )
    p.add_argument("graphml")
    p.add_argument("source", type=int)
    p.add_argument("target", type=int)
    p.add_argument("--steps", type=int, default=21)
    p.add_argument("--output", default="results/pareto.csv")
    a = p.parse_args()
    G = ox.load_graphml(a.graphml, edge_dtypes={"effort": float})
    rows = pareto_sweep(G, a.source, a.target, a.steps)
    if not rows:
        raise SystemExit("No route found")
    output = Path(a.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["alpha", "distance", "effort", "path", "edges"]
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    **row,
                    "path": json.dumps(row["path"]),
                    "edges": json.dumps(row["edges"]),
                }
            )


if __name__ == "__main__":
    main()
