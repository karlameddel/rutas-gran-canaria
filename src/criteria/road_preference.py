"""Preferencia de vías: penalización del coste según el tipo de vía (``highway`` de OSM).

Cada arista recibe ``pref_factor`` >= 1. Son solo PENALIZACIONES (nunca bonificaciones),
así ``length`` sigue siendo cota inferior del coste y las heurísticas de A* se mantienen
admisibles.

Los valores por defecto son supuestos razonables, no datos: hay que justificarlos en la
memoria y, mejor, hacer un análisis de sensibilidad (p. ej. con y sin penalización).
"""
from __future__ import annotations

import ast

import networkx as nx

PENALTIES = {
    "walk": {
        "trunk": 1.5, "trunk_link": 1.5,
        "primary": 1.3, "primary_link": 1.3,
        "secondary": 1.15, "secondary_link": 1.15,
        "steps": 1.5,
    },
    "bike": {
        "motorway": 3.0, "motorway_link": 3.0,
        "trunk": 2.5, "trunk_link": 2.5,
        "primary": 1.8, "primary_link": 1.8,
        "secondary": 1.4, "secondary_link": 1.4,
        "tertiary": 1.15, "tertiary_link": 1.15,
        "steps": 3.0,
        "footway": 1.3, "pedestrian": 1.3,
    },
}


def _as_list(highway) -> list:
    """``highway`` puede ser un str, una lista, o una lista guardada como texto en graphml."""
    if highway is None:
        return []
    if isinstance(highway, (list, tuple, set)):
        return list(highway)
    if isinstance(highway, str) and highway.startswith("["):
        try:
            parsed = ast.literal_eval(highway)
            if isinstance(parsed, (list, tuple)):
                return list(parsed)
        except (ValueError, SyntaxError):
            pass
    return [highway]


def scaled_penalties(scale: float) -> dict:
    """``PENALTIES`` con cada penalización multiplicada por ``scale``: ``1 + scale·(f − 1)``.

    ``scale = 0`` quita todas las penalizaciones, ``1`` deja las de por defecto y ``2`` las
    duplica. Para el análisis de sensibilidad.
    """
    if scale < 0:
        raise ValueError("scale debe ser >= 0 (los factores no pueden bajar de 1).")
    return {
        mode: {h: 1.0 + scale * (f - 1.0) for h, f in table.items()}
        for mode, table in PENALTIES.items()
    }


def highway_factor(highway, mode: str, penalties: dict | None = None) -> float:
    """Factor de penalización de una arista. Si hay varios tipos, se toma el más penalizado."""
    table = (penalties or PENALTIES)[mode]
    return max([table.get(h, 1.0) for h in _as_list(highway)] or [1.0])


def add_road_preference(G: nx.MultiDiGraph, mode: str, penalties: dict | None = None):
    """Añade ``pref_factor`` (>= 1) a cada arista."""
    table = (penalties or PENALTIES)[mode]
    if any(f < 1.0 for f in table.values()):
        raise ValueError("Los factores deben ser >= 1 (solo penalizaciones) para no romper A*.")
    for _, _, data in G.edges(data=True):
        data["pref_factor"] = highway_factor(data.get("highway"), mode, penalties)
    return G
