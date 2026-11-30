"""Pesos del grafo: prepara el grafo con elevación, pendiente y esfuerzo, y lo cachea en disco.

Atributos de arista que deja listos para los algoritmos (``weight=...``):

* ``length``       metros (de graph_loader)
* ``travel_time``  segundos (de graph_loader)
* ``grade``        pendiente con signo (fracción)
* ``effort``       esfuerzo en metros equivalentes en llano
* ``pref_factor``  penalización por tipo de vía (>= 1)
* ``effort_pref``  ``effort * pref_factor``

Uso (desde la raíz del repo, la primera vez):

    python -m src.data.weights --mode walk --dem data/mdt_gran_canaria.tif
"""
from __future__ import annotations

import argparse
from pathlib import Path

import networkx as nx

from src.criteria import elevation as elev
from src.criteria import road_preference as pref

DATA_DIR = Path(__file__).resolve().parents[2] / "data"

NODE_DTYPES = {"elevation": float}
EDGE_DTYPES = {
    "grade": float,
    "effort": float,
    "pref_factor": float,
    "effort_pref": float,
}


def add_combined_weights(G: nx.MultiDiGraph) -> nx.MultiDiGraph:
    """Añade ``effort_pref`` = effort * pref_factor."""
    for _, _, d in G.edges(data=True):
        d["effort_pref"] = d["effort"] * d["pref_factor"]
    return G


def add_blended_weight(G: nx.MultiDiGraph, alpha: float, name: str | None = None) -> str:
    """Añade un peso mezclado ``(1 - alpha) * length + alpha * effort`` y devuelve su nombre.

    Length y effort están en las mismas unidades (metros), así que se pueden mezclar sin
    normalizar. alpha=0 es la ruta más corta y alpha=1 la de menor esfuerzo; barrer alpha
    en [0, 1] da una aproximación del frente de Pareto distancia/esfuerzo.
    """
    if not 0.0 <= alpha <= 1.0:
        raise ValueError("alpha debe estar entre 0 y 1")
    name = name or f"blend_{alpha:.2f}"
    for _, _, d in G.edges(data=True):
        d[name] = (1.0 - alpha) * d["length"] + alpha * d["effort"]
    return name


def blended_min_factor(alpha: float, mode: str) -> float:
    """Cota inferior de ``blend / length``: para escalar la heurística de A* con ese peso."""
    return (1.0 - alpha) + alpha * elev.EFFORT_MIN_FACTOR[mode]


def _check_numeric(G: nx.MultiDiGraph) -> None:
    """Falla si, al recargar el graphml, los atributos propios han vuelto como texto."""
    for _, _, d in G.edges(data=True):
        for key in ("length", "grade", "effort", "pref_factor", "effort_pref"):
            if not isinstance(d.get(key), float):
                raise TypeError(
                    f"El atributo de arista {key!r} no es float al recargar el grafo "
                    f"({type(d.get(key)).__name__}). Revisad edge_dtypes en load_graphml."
                )
        break
    for _, d in G.nodes(data=True):
        if not isinstance(d.get("elevation"), float):
            raise TypeError("El atributo de nodo 'elevation' no es float al recargar el grafo.")
        break


def prepare_graph(
    mode: str = "walk",
    dem_paths=None,
    force: bool = False,
    smooth_iterations: int = 1,
) -> nx.MultiDiGraph:
    """Devuelve el grafo de ``mode`` ("walk" o "bike") con todos los pesos del proyecto.

    La primera vez hay que pasar ``dem_paths`` (ruta o lista de rutas del MDT); después se
    lee de ``data/gran_canaria_{mode}_effort.graphml``.
    """
    if mode not in ("walk", "bike"):
        raise ValueError("El esfuerzo solo está definido para 'walk' y 'bike'.")
    import osmnx as ox

    path = DATA_DIR / f"gran_canaria_{mode}_effort.graphml"
    if path.exists() and not force:
        G = ox.load_graphml(path, node_dtypes=NODE_DTYPES, edge_dtypes=EDGE_DTYPES)
        _check_numeric(G)
        return G

    if dem_paths is None:
        raise ValueError("Primera vez: indicad el MDT con dem_paths (o --dem en la terminal).")

    from src.data.graph_loader import load_graph

    G = load_graph(mode)
    elev.add_node_elevations(G, dem_paths, smooth_iterations)
    elev.add_edge_grades(G)
    elev.add_edge_effort(G, mode)
    pref.add_road_preference(G, mode)
    add_combined_weights(G)

    DATA_DIR.mkdir(exist_ok=True)
    ox.save_graphml(G, path)
    return G


def main() -> None:
    p = argparse.ArgumentParser(description="Prepara el grafo con pendiente y esfuerzo.")
    p.add_argument("--mode", choices=["walk", "bike"], default="walk")
    p.add_argument("--dem", nargs="+", required=True, help="GeoTIFF(s) del MDT")
    p.add_argument("--smooth", type=int, default=1, help="iteraciones de suavizado de elevación")
    p.add_argument("--force", action="store_true", help="recalcular aunque exista la caché")
    a = p.parse_args()
    G = prepare_graph(a.mode, a.dem, force=a.force, smooth_iterations=a.smooth)
    print(f"Nodos: {len(G):,}  Aristas: {G.number_of_edges():,}")
    for k, v in elev.grade_stats(G).items():
        print(f"  {k}: {v:.4f}" if isinstance(v, float) else f"  {k}: {v}")


if __name__ == "__main__":
    main()
