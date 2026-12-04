"""Mapa de zonas aisladas por la pendiente, con las funciones comunes de ``map_visualizer``.

Lee los CSV que genera ``python -m src.experiments.analysis`` y dibuja, sobre el fondo de
``map_visualizer``:

* **Orígenes** coloreados por el índice de aislamiento (ida y vuelta), con ``points_map``.
  Al pasar el ratón se ve el índice, la altitud y los nodos alcanzables con cada presupuesto.
  Los orígenes con pocos nodos alcanzables van en gris, en su propia capa.
* **Zonas de ~1 km**: aislamiento medio por celda (capa apagada al abrir).
* **Rutas** (opcional, capa apagada al abrir): los pares en los que más se diferencian la
  ruta más corta y la de menor esfuerzo, con los mismos colores que ``make_maps`` (azul: más corta; rojo: menor
  esfuerzo).

Lleva la nota de Copernicus, obligatoria porque el índice sale del modelo de elevación.

Uso, desde la raíz del repo y después de ``analysis``:

    python -m src.experiments.make_maps --only aislamiento
    python -m src.visualization.isolation_map --mode walk --zone laspalmas --seed 42 --routes 5
"""
from __future__ import annotations

import html
from pathlib import Path

import folium
import pandas as pd
from branca.colormap import LinearColormap

from src.experiments import analysis
from src.visualization import map_visualizer as mv

CELL = 0.01            # tamaño de celda en grados (~1 km)
VMAX_QUANTILE = 0.98   # la escala se corta aquí para que un valor extremo no apague el resto
SHORT_COLOR = mv.PALETTE[0]    # azul, como "Más corta" en make_maps
EFFORT_COLOR = mv.PALETTE[1]   # rojo, como "Menor esfuerzo"
MODE_NAMES = {"walk": "a pie", "bike": "en bici"}
ZONE_NAMES = {"isla": "Gran Canaria", "laspalmas": "Las Palmas de Gran Canaria"}


# --- Datos ----------------------------------------------------------------------------------

def results_paths(mode: str, zone: str, seed: int | None = None, results_dir=None) -> dict:
    """Ficheros de ``analysis`` para ese modo, zona y semilla (None = ejecución sin --seeds)."""
    base = Path(results_dir or analysis.RESULTS_DIR)
    tag = f"{mode}_{zone}" + (f"_s{seed}" if seed is not None else "")
    return {"isolation": base / f"isolation_{tag}.csv",
            "routes": base / f"route_comparison_{tag}.csv"}


def find_results(mode: str, zone: str, results_dir=None):
    """Semilla de los resultados disponibles: None si hay ejecución sin --seeds, si no la
    menor semilla encontrada; ``False`` si no hay ninguno."""
    base = Path(results_dir or analysis.RESULTS_DIR)
    if results_paths(mode, zone, None, base)["isolation"].exists():
        return None
    seeds = sorted(int(p.stem.rsplit("_s", 1)[1])
                   for p in base.glob(f"isolation_{mode}_{zone}_s*.csv")
                   if p.stem.rsplit("_s", 1)[1].isdigit())
    return seeds[0] if seeds else False


def load_results(mode: str, zone: str, seed: int | None = None, results_dir=None):
    """(aislamiento, rutas); rutas es None si no existe su CSV."""
    paths = results_paths(mode, zone, seed, results_dir)
    if not paths["isolation"].exists():
        extra = f" --seeds {seed}" if seed is not None else ""
        raise FileNotFoundError(
            f"No existe {paths['isolation']}. Ejecutad antes:\n"
            f"  python -m src.experiments.analysis --mode {mode} --zone {zone}{extra}")
    iso = pd.read_csv(paths["isolation"])
    routes = pd.read_csv(paths["routes"]) if paths["routes"].exists() else None
    return iso, routes


def top_route_pairs(routes: pd.DataFrame | None, n: int) -> pd.DataFrame:
    """Los ``n`` pares con más esfuerzo extra en la ruta más corta (solo rutas distintas)."""
    if routes is None or routes.empty or n <= 0:
        return pd.DataFrame()
    diff = routes[~routes["same_route"].astype(bool)]
    return diff.sort_values("extra_effort_pct", ascending=False).head(n)


# --- Mapa -----------------------------------------------------------------------------------

def _scale(iso: pd.DataFrame) -> tuple[float, float]:
    valid = iso[iso["valid"].astype(bool)] if "valid" in iso else iso
    vmax = float(valid["isolation"].quantile(VMAX_QUANTILE)) if len(valid) else 1.0
    return 0.0, max(vmax, 0.05)


def add_cells(m, iso: pd.DataFrame, vmin: float, vmax: float, show: bool = False):
    """Capa con el aislamiento medio por celda de ~1 km (solo orígenes válidos)."""
    cmap = LinearColormap(list(mv.VIRIDIS), vmin=vmin, vmax=vmax)
    cells = analysis.summarize_by_cell(iso, cell=CELL, min_nodes=3)
    group = folium.FeatureGroup(name=f"Zonas de ~1 km ({len(cells)})", show=show)
    for _, c in cells.iterrows():
        color = cmap(min(max(float(c["isolation"]), vmin), vmax))
        folium.Rectangle(
            bounds=[[c["cy"], c["cx"]], [c["cy"] + CELL, c["cx"] + CELL]],
            color=color, weight=1, fill=True, fill_color=color, fill_opacity=0.6,
            tooltip=html.escape(f"Aislamiento medio {c['isolation']:.2f} · {int(c['n'])} "
                                f"orígenes · altitud media {c['elevation']:.0f} m"),
        ).add_to(group)
    group.add_to(m)
    return m


def add_routes(m, G, pairs: pd.DataFrame, route_fn=None):
    """Capa con los pares: ruta más corta (azul) y de menor esfuerzo (rojo)."""
    route_fn = route_fn or analysis._nx_route
    by_text = {str(n): n for n in G.nodes}     # el CSV puede cambiar el tipo del nodo
    group = folium.FeatureGroup(
        name=(f'<span style="color:{SHORT_COLOR}">&#9632;</span> más corta · '
              f'<span style="color:{EFFORT_COLOR}">&#9632;</span> menor esfuerzo '
              f"({len(pairs)} pares)"),
        show=False)   # apagada al abrir: los marcadores tapan la zona más aislada
    for _, p in pairs.iterrows():
        s, t = by_text.get(str(p["source"])), by_text.get(str(p["target"]))
        if s is None or t is None:
            continue
        text = (f"Más corta: {p['length_short']:.0f} m · esfuerzo {p['effort_short']:.0f}\n"
                f"Menor esfuerzo: {p['length_effort_route']:.0f} m · esfuerzo "
                f"{p['effort_effort_route']:.0f}\n"
                f"La más corta cuesta un {p['extra_effort_pct']:.1f} % más de esfuerzo")
        tip = html.escape(text).replace("\n", "<br>")
        for weight, color, w in (("length", SHORT_COLOR, 6), ("effort", EFFORT_COLOR, 3)):
            path = route_fn(G, s, t, weight)
            if path:
                folium.PolyLine(mv.route_coords(G, path, weight), color=color, weight=w,
                                opacity=0.85, tooltip=tip).add_to(group)
        mv.add_endpoints(group, G, s, t)          # mismos marcadores que los mapas de Sara
    group.add_to(m)
    return m


def _layer_control_last(m):
    """Lleva el control de capas al final del mapa.

    ``points_map`` lo añade al terminar; si después se añaden más capas, el control queda
    escrito antes que ellas en el HTML, el navegador no las encuentra y el control no se
    muestra. Moverlo al final lo arregla.
    """
    for key, child in list(m._children.items()):
        if isinstance(child, folium.LayerControl):
            del m._children[key]
            m.add_child(child, name=key)
    return m


def isolation_map(iso: pd.DataFrame, title: str | None = None, routes=None, G=None,
                  n_routes: int = 0, route_fn=None, cells_on: bool = False):
    """Mapa completo: orígenes (``points_map``), zonas de ~1 km y, si hay grafo, rutas."""
    vmin, vmax = _scale(iso)
    m = mv.points_map(
        iso, "isolation",
        caption="Índice de aislamiento (0 = la pendiente no influye)",
        title=title, vmin=vmin, vmax=vmax,
        tooltip_cols=("elevation", "reach_length_round_trip", "reach_effort_round_trip"),
        attribution=mv.COPERNICUS_ATTRIBUTION,
    )
    add_cells(m, iso, vmin, vmax, show=cells_on)
    pairs = top_route_pairs(routes, n_routes)
    if G is not None and len(pairs):
        add_routes(m, G, pairs, route_fn)
    return _layer_control_last(m)


def title_for(mode: str, zone: str, seed=None) -> str:
    seed_txt = f" · semilla {seed}" if seed is not None else ""
    return (f"Aislamiento por pendiente {MODE_NAMES.get(mode, mode)} · "
            f"{ZONE_NAMES.get(zone, zone)}{seed_txt}")


def main() -> None:
    import argparse

    p = argparse.ArgumentParser(description="Mapa de zonas aisladas por la pendiente.")
    p.add_argument("--mode", choices=list(MODE_NAMES), default="walk")
    p.add_argument("--zone", choices=list(analysis.ZONES), default="laspalmas")
    p.add_argument("--seed", type=int, default=None,
                   help="semilla de los ficheros *_s42...; por defecto, la que haya")
    p.add_argument("--routes", type=int, default=0,
                   help="dibujar los N pares con más diferencia (carga el grafo con esfuerzo)")
    p.add_argument("--algo", choices=["networkx", "dijkstra"], default="dijkstra")
    p.add_argument("--out", type=Path, default=analysis.RESULTS_DIR / "maps")
    a = p.parse_args()

    seed = a.seed if a.seed is not None else find_results(a.mode, a.zone)
    if seed is False:
        seed = None                                   # load_results explica qué ejecutar
    iso, routes = load_results(a.mode, a.zone, seed)
    G = route_fn = None
    if a.routes > 0 and routes is not None:
        from src.data.weights import prepare_graph

        G = prepare_graph(a.mode)
        _, route_fn = analysis.algorithm_functions(a.algo)
    m = isolation_map(iso, title_for(a.mode, a.zone, seed), routes, G, a.routes, route_fn)
    seed_tag = f"_s{seed}" if seed is not None else ""
    out = mv.save_map(m, a.out / f"aislamiento_{a.mode}_{a.zone}{seed_tag}.html")
    print(f"Mapa guardado en {out}")


if __name__ == "__main__":
    main()
