"""Genera los mapas interactivos del proyecto en ``results/maps/`` (HTML, se abren en el navegador).

* ``algoritmos_drive.html``: la misma consulta con cada algoritmo (coste, nodos expandidos y
  tiempo al pasar el ratón por la ruta o en el control de capas).
* ``criterios_drive.html``: ruta más corta frente a ruta más rápida en coche.
* ``modos.html``: la misma consulta en coche (más rápida), a pie y en bici (más cortas).
* ``criterios_walk.html`` y ``criterios_bike.html``: más corta frente a menor esfuerzo. Solo si
  ya existe el grafo con esfuerzo (``python -m src.data.weights``); si no, se avisa y se salta.
* ``isocronas_drive.html`` e ``isocronas_walk.html``: zona alcanzable a 5, 10, 15 y 20 min.

Uso (desde la raíz del repo):

    python -m src.experiments.make_maps
    python -m src.experiments.make_maps --only algoritmos isocronas
"""
from __future__ import annotations

import argparse
from pathlib import Path
from time import perf_counter

RESULTS_DIR = Path(__file__).resolve().parents[2] / "results" / "maps"
DATA_DIR = Path(__file__).resolve().parents[2] / "data"

# (lat, lon) de los puntos de las consultas
PLACES = {
    "San Telmo (Las Palmas)": (28.1105, -15.4185),
    "Faro de Maspalomas": (27.7360, -15.5995),
    "Tejeda": (27.9950, -15.6150),
    "Vegueta": (28.1010, -15.4140),
    "Campus de Tafira (ULPGC)": (28.0710, -15.4540),
}
ISOCHRONE_MINUTES = (5, 10, 15, 20)
MAPS = ("algoritmos", "criterios", "modos", "esfuerzo", "isocronas")


def _node(G, place: str):
    import osmnx as ox

    lat, lon = PLACES[place]
    return ox.distance.nearest_nodes(G, X=lon, Y=lat)


def _load(mode: str):
    from src.data.graph_loader import load_graph

    print(f"Cargando la red {mode}...")
    return load_graph(mode)


def map_algorithms(G, origin="San Telmo (Las Palmas)", dest="Faro de Maspalomas", weight="length"):
    """Misma consulta con cada algoritmo propio; devuelve el mapa y la tabla de resultados."""
    import pandas as pd

    from src.algorithms.astar import astar
    from src.algorithms.bellman_ford import bellman_ford
    from src.algorithms.bidirectional import bidirectional
    from src.algorithms.dijkstra import dijkstra
    from src.algorithms.heuristics import build_heuristic
    from src.visualization.map_visualizer import routes_map

    s, t = _node(G, origin), _node(G, dest)
    alt = build_heuristic(G, weight, "alt")
    algorithms = {
        "Dijkstra": dijkstra,
        "Bidireccional": bidirectional,
        "A* (ALT)": lambda G_, s_, t_, w: astar(G_, s_, t_, w, alt),
        "Bellman-Ford": bellman_ford,
    }
    results, info, rows = {}, {}, []
    for name, fn in algorithms.items():
        start = perf_counter()
        r = fn(G, s, t, weight)
        ms = 1000 * (perf_counter() - start)
        unit = "relajaciones" if name == "Bellman-Ford" else "nodos expandidos"
        results[name] = r
        info[name] = f"{r.expanded:,} {unit} · {ms:,.0f} ms".replace(",", ".")
        rows.append({"algoritmo": name, "coste": r.cost, "expandidos": r.expanded,
                     "unidad": unit, "ms": ms})
    m = routes_map(G, results, weight, info=info,
                   title=f"{origin} → {dest}: mismo camino con cada algoritmo ({weight})")
    return m, pd.DataFrame(rows)


def map_criteria_drive(G, origin="San Telmo (Las Palmas)", dest="Tejeda"):
    """Más corta (length) frente a más rápida (travel_time) en coche."""
    from src.algorithms.dijkstra import dijkstra
    from src.visualization.map_visualizer import routes_map

    s, t = _node(G, origin), _node(G, dest)
    routes = {
        "Más corta": dijkstra(G, s, t, "length"),
        "Más rápida": dijkstra(G, s, t, "travel_time"),
    }
    return routes_map(G, routes, weight={"Más corta": "length", "Más rápida": "travel_time"},
                      title=f"Coche, {origin} → {dest}: más corta frente a más rápida")


def map_modes(graphs: dict, origin="Vegueta", dest="Campus de Tafira (ULPGC)"):
    """La misma consulta en cada red: coche (más rápida), a pie y en bici (más cortas)."""
    from src.algorithms.dijkstra import dijkstra
    from src.visualization.map_visualizer import routes_map

    labels = {"drive": "Coche (más rápida)", "walk": "A pie (más corta)", "bike": "Bici (más corta)"}
    weights = {"drive": "travel_time", "walk": "length", "bike": "length"}
    routes, by_label, w = {}, {}, {}
    for mode, G in graphs.items():
        label = labels[mode]
        routes[label] = dijkstra(G, _node(G, origin), _node(G, dest), weights[mode])
        by_label[label] = G
        w[label] = weights[mode]
    first = next(iter(graphs.values()))
    return routes_map(first, routes, weight=w, graphs=by_label,
                      title=f"{origin} → {dest} en coche, a pie y en bici")


def map_criteria_effort(G, mode, origin="Vegueta", dest="Campus de Tafira (ULPGC)"):
    """Más corta frente a menor esfuerzo (y frente a la preferida, si hay ``effort_pref``)."""
    from src.algorithms.dijkstra import dijkstra
    from src.visualization.map_visualizer import COPERNICUS_ATTRIBUTION, routes_map

    s, t = _node(G, origin), _node(G, dest)
    weights = {"Más corta": "length", "Menor esfuerzo": "effort"}
    edge = next(iter(G.edges(data=True)))[2]
    if "effort_pref" in edge:
        weights["Menor esfuerzo y vías preferidas"] = "effort_pref"
    routes = {label: dijkstra(G, s, t, w) for label, w in weights.items()}
    name = "A pie" if mode == "walk" else "Bici"
    return routes_map(G, routes, weight=weights, attribution=COPERNICUS_ATTRIBUTION,
                      title=f"{name}, {origin} → {dest}: más corta frente a menor esfuerzo")


def map_isochrones(G, mode, origin="San Telmo (Las Palmas)", minutes=ISOCHRONE_MINUTES):
    from src.visualization.map_visualizer import isochrone_map

    name = {"drive": "en coche", "walk": "a pie", "bike": "en bici"}[mode]
    return isochrone_map(G, _node(G, origin), [60 * m for m in minutes], "travel_time",
                         title=f"Hasta dónde se llega {name} desde {origin}")


def main() -> None:
    from src.visualization.map_visualizer import save_map

    p = argparse.ArgumentParser(description="Genera los mapas interactivos en results/maps/.")
    p.add_argument("--only", nargs="+", choices=MAPS, default=list(MAPS))
    p.add_argument("--out", type=Path, default=RESULTS_DIR)
    a = p.parse_args()

    graphs = {}

    def graph(mode):
        if mode not in graphs:
            graphs[mode] = _load(mode)
        return graphs[mode]

    def done(m, name):
        print(f"  -> {save_map(m, a.out / name)}")

    if "algoritmos" in a.only:
        print("Mapa de algoritmos (Bellman-Ford tarda unos segundos)...")
        m, table = map_algorithms(graph("drive"))
        print(table.round(1).to_string(index=False))
        done(m, "algoritmos_drive.html")
    if "criterios" in a.only:
        print("Mapa de criterios en coche...")
        done(map_criteria_drive(graph("drive")), "criterios_drive.html")
    if "modos" in a.only:
        print("Mapa de coche, a pie y en bici...")
        done(map_modes({m: graph(m) for m in ("drive", "walk", "bike")}), "modos.html")
    if "esfuerzo" in a.only:
        for mode in ("walk", "bike"):
            if not (DATA_DIR / f"gran_canaria_{mode}_effort.graphml").exists():
                print(f"Sin grafo con esfuerzo para {mode}: se salta (python -m src.data.weights).")
                continue
            from src.data.weights import prepare_graph

            print(f"Mapa de esfuerzo ({mode})...")
            done(map_criteria_effort(prepare_graph(mode), mode), f"criterios_{mode}.html")
    if "isocronas" in a.only:
        for mode in ("drive", "walk"):
            print(f"Isócronas ({mode})...")
            done(map_isochrones(graph(mode), mode), f"isocronas_{mode}.html")


if __name__ == "__main__":
    main()
