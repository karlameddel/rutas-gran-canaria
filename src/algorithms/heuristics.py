"""Admissible lower bounds, calibrated against actual edge weights."""

from math import radians, sin, cos, asin, sqrt, inf, isfinite


def haversine(a, b):
    lat1, lon1 = map(radians, a)
    lat2, lon2 = map(radians, b)
    q = (
        sin((lat2 - lat1) / 2) ** 2
        + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * 6371009 * asin(sqrt(min(1, max(0, q))))


def build_heuristic(G, weight="length", kind="haversine"):
    if kind == "zero":
        return lambda u, v: 0.0
    if kind not in ("haversine", "chord"):
        raise ValueError(f"Unknown heuristic: {kind}")
    coords = {n: (float(d["y"]), float(d["x"])) for n, d in G.nodes(data=True)}
    if not all(-90 <= y <= 90 and -180 <= x <= 180 for y, x in coords.values()):
        raise ValueError("Expected unprojected geographic coordinates")
    factor = inf
    for u, v, d in G.edges(data=True):
        w = float(d[weight])
        if not isfinite(w) or w < 0:
            raise ValueError("Weights must be finite and non-negative")
        distance = haversine(coords[u], coords[v])
        if distance > 0:
            factor = min(factor, w / distance)
    factor = max(0, factor * (1 - 1e-12)) if isfinite(factor) else 0.0

    def estimate(u, v):
        distance = haversine(coords[u], coords[v])
        if kind == "chord":
            distance = 2 * 6371009 * sin(distance / (2 * 6371009))
        return factor * distance

    return estimate
