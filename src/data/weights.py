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
import math
from pathlib import Path

import networkx as nx

from src.criteria import elevation as elev
from src.criteria import road_preference as pref

DATA_DIR = Path(__file__).resolve().parents[2] / "data"

NODE_DTYPES = {"elevation": float, "elevation_raw": float}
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


_EDGE_KEYS = ("length", "grade", "effort", "pref_factor", "effort_pref")


def _check_numeric(G: nx.MultiDiGraph) -> None:
    """Falla si, al recargar el graphml, algún atributo propio no es un float finito.

    Comprueba TODAS las aristas y TODOS los nodos (no solo el primero): el graphml puede
    devolver como texto o como NaN solo algunos valores.
    """
    for u, v, d in G.edges(data=True):
        for key in _EDGE_KEYS:
            value = d.get(key)
            if not isinstance(value, float) or not math.isfinite(value):
                raise TypeError(
                    f"Arista {u}->{v}: el atributo {key!r} no es un float finito al recargar "
                    f"el grafo (valor: {value!r}). Revisad edge_dtypes en load_graphml."
                )
    for n, d in G.nodes(data=True):
        value = d.get("elevation")
        if not isinstance(value, float) or not math.isfinite(value):
            raise TypeError(
                f"Nodo {n}: 'elevation' no es un float finito al recargar el grafo "
                f"(valor: {value!r}). Revisad node_dtypes en load_graphml."
            )


def prepare_graph(
    mode: str = "walk",
    dem_paths=None,
    force: bool = False,
    smooth_iterations: int = 1,
    smooth_max_distance: float | None = elev.SMOOTH_MAX_DISTANCE,
) -> nx.MultiDiGraph:
    """Devuelve el grafo de ``mode`` ("walk" o "bike") con todos los pesos del proyecto.

    La primera vez hay que pasar ``dem_paths`` (ruta o lista de rutas del MDT); después se
    lee de ``data/gran_canaria_{mode}_effort.graphml``.

    Los parámetros de suavizado solo se aplican al calcular (primera vez o con ``force``): la
    caché no recuerda con qué parámetros se hizo. Si los cambiáis, usad ``force=True``.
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
    elev.add_node_elevations(G, dem_paths, smooth_iterations, smooth_max_distance)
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
    p.add_argument("--smooth", type=int, default=1,
                   help="iteraciones de suavizado de elevación (0 = sin suavizar)")
    p.add_argument("--smooth-distance", type=float, default=elev.SMOOTH_MAX_DISTANCE,
                   help="solo se promedia con vecinos a esta distancia (m) o menos; "
                        "0 = no suavizar")
    p.add_argument("--force", action="store_true", help="recalcular aunque exista la caché")
    a = p.parse_args()
    iterations = 0 if a.smooth_distance <= 0 else a.smooth
    G = prepare_graph(a.mode, a.dem, force=a.force, smooth_iterations=iterations,
                      smooth_max_distance=a.smooth_distance)
    print(f"Nodos: {len(G):,}  Aristas: {G.number_of_edges():,}")
    print("\nPendiente del grafo guardado:")
    for k, v in elev.grade_stats(G).items():
        print(f"  {k}: {v:.4f}" if isinstance(v, float) else f"  {k}: {v}")
    print("\nEfecto del suavizado (desde elevation_raw):")
    for name, stats in elev.smoothing_report(
            G, max(a.smooth, 1),
            a.smooth_distance if a.smooth_distance > 0 else elev.SMOOTH_MAX_DISTANCE).items():
        print(f"  [{name}]")
        for k, v in stats.items():
            print(f"    {k}: {v:.4f}" if isinstance(v, float) else f"    {k}: {v}")


if __name__ == "__main__":
    main()
