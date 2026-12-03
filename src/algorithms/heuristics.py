"""Admissible heuristics for shortest-path routing."""

import math
import random

import networkx as nx

EARTH_RADIUS = 6371009


def haversine(a, b):
    """Return the great-circle distance in metres."""
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)

    q = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )

    return 2 * EARTH_RADIUS * math.asin(math.sqrt(min(1.0, max(0.0, q))))


def build_alt_heuristic(
    G,
    weight="length",
    n_landmarks=4,
    seed=42,
    selection="farthest",
):
    """Precompute landmark distances for directed ALT routing."""

    if n_landmarks < 1:
        raise ValueError("At least one landmark is required")

    if len(G) == 0:
        raise ValueError("The graph is empty")

    if selection not in ("random", "farthest"):
        raise ValueError("Unknown landmark selection strategy")

    for _, _, data in G.edges(data=True):
        cost = float(data[weight])

        if not math.isfinite(cost) or cost < 0:
            raise ValueError("Invalid edge weight")

    rng = random.Random(seed)

    component = max(
        nx.strongly_connected_components(G),
        key=len,
    )

    nodes = sorted(component, key=repr)
    n_landmarks = min(n_landmarks, len(nodes))

    reversed_graph = G.reverse(copy=False)

    tables = []
    landmarks = []

    nearest = {node: math.inf for node in nodes}

    if selection == "random":
        random_landmarks = rng.sample(nodes, n_landmarks)

    for i in range(n_landmarks):

        if selection == "random":
            landmark = random_landmarks[i]

        elif i == 0:
            landmark = rng.choice(nodes)

        else:
            landmark = max(
                (node for node in nodes if node not in landmarks),
                key=lambda node: nearest[node],
            )

        landmarks.append(landmark)

        forward = nx.single_source_dijkstra_path_length(
            G,
            landmark,
            weight=weight,
        )

        backward = nx.single_source_dijkstra_path_length(
            reversed_graph,
            landmark,
            weight=weight,
        )

        tables.append((forward, backward))

        if selection == "farthest":
            for node in nodes:
                separation = (forward[node] + backward[node]) / 2

                nearest[node] = min(
                    nearest[node],
                    separation,
                )

    def estimate(node, target):
        if node == target:
            return 0.0

        lower_bound = 0.0

        for forward, backward in tables:

            if node in forward and target in forward:
                lower_bound = max(
                    lower_bound,
                    forward[target] - forward[node],
                )

            if node in backward and target in backward:
                lower_bound = max(
                    lower_bound,
                    backward[node] - backward[target],
                )

        return lower_bound * (1.0 - 1e-12)

    return estimate


def build_heuristic(G, weight="length", kind="haversine"):
    """Build a reusable heuristic for a fixed graph and weight.

    Build once and reuse across multiple routing queries.
    Rebuild after modifying graph topology or edge weights.
    """

    if kind == "zero":
        return lambda u, v: 0.0

    if kind == "alt":
        return build_alt_heuristic(
            G,
            weight,
            n_landmarks=4,
            selection="farthest",
        )

    if kind == "alt_random":
        return build_alt_heuristic(
            G,
            weight,
            n_landmarks=4,
            selection="random",
        )

    if kind == "alt_8":
        return build_alt_heuristic(
            G,
            weight,
            n_landmarks=8,
            selection="farthest",
        )

    if kind != "haversine":
        raise ValueError(f"Unknown heuristic: {kind}")

    coords = {
        node: (float(data["y"]), float(data["x"])) for node, data in G.nodes(data=True)
    }

    if not all(-90 <= y <= 90 and -180 <= x <= 180 for y, x in coords.values()):
        raise ValueError("Expected unprojected geographic coordinates")

    factor = math.inf

    for u, v, data in G.edges(data=True):

        cost = float(data[weight])

        if not math.isfinite(cost) or cost < 0:
            raise ValueError("Weights must be finite and non-negative")

        distance = haversine(coords[u], coords[v])

        if distance > 0:
            factor = min(factor, cost / distance)

    if math.isfinite(factor):
        factor = max(0.0, factor * (1.0 - 1e-12))
    else:
        factor = 0.0

    def estimate(u, v):
        return factor * haversine(coords[u], coords[v])

    return estimate
