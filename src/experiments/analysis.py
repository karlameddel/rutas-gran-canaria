"""Análisis de la pregunta de investigación: ¿qué zonas quedan "aisladas" por la pendiente?

Dos análisis sobre un grafo ya preparado con ``src.data.weights.prepare_graph``:

1. ``isolation_index``: desde cada origen, cuántos nodos se alcanzan con un presupuesto de R
   metros de distancia frente a R metros de esfuerzo (esfuerzo = metros equivalentes en
   llano). En terreno llano ambos coinciden (índice 0). Un índice de 0,3 significa que, con
   el esfuerzo de caminar R metros en llano, se alcanza un 30 % menos de nodos que con R
   metros de distancia. Negativo = la pendiente ayuda (bajadas).
   Se calcula en tres sentidos, porque bajar cuesta menos que el llano y las zonas altas
   salen muy accesibles si solo se mide salir:
     * ``out``:        salir del origen (ida).
     * ``in``:         llegar al origen (vuelta, sobre el grafo invertido).
     * ``round_trip``: ida y vuelta con un presupuesto TOTAL de R (nodos v con
                       coste(origen->v) + coste(v->origen) <= R). Es el valor por defecto de la
                       columna ``isolation``.
2. ``route_comparison``: en pares aleatorios, cuánto esfuerzo extra cuesta la ruta más corta
   frente a la de menor esfuerzo, y cuánta distancia extra tiene la ruta de menor esfuerzo.

Por defecto usa NetworkX para los caminos mínimos. Para usar vuestros algoritmos, pasad
``reach_fn`` / ``route_fn`` (ver las firmas más abajo).

Uso (desde la raíz del repo, con el grafo ya preparado):

    python -m src.experiments.analysis --mode walk
"""
from __future__ import annotations

import math
import random
from pathlib import Path

import networkx as nx
import pandas as pd

try:  # SEED vive en src/config.py desde la PR de María; hasta entonces, valor por defecto
    from src.config import SEED
except ImportError:
    SEED = 42

RESULTS_DIR = Path(__file__).resolve().parents[2] / "results"


# --- Caminos mínimos por defecto (NetworkX) -----------------------------------------------

def _nx_reach(G, source, radius, weight) -> dict:
    """Nodos alcanzables con coste <= radius: {nodo: coste}. Firma de ``reach_fn``."""
    return nx.single_source_dijkstra_path_length(G, source, cutoff=radius, weight=weight)


def _nx_route(G, source, target, weight):
    """Camino mínimo como lista de nodos, o None si no hay. Firma de ``route_fn``."""
    try:
        return nx.shortest_path(G, source, target, weight=weight)
    except nx.NetworkXNoPath:
        return None


# --- 1. Índice de aislamiento -------------------------------------------------------------

DIRECTIONS = ("out", "in", "round_trip")


def _reach_sizes(G, rev, n, radius, weight, reach_fn) -> dict:
    """Nº de nodos alcanzables desde ``n`` con presupuesto ``radius`` en cada sentido.

    ``out``/``in`` usan ``radius`` en un solo sentido; ``round_trip`` cuenta los nodos con
    ida + vuelta <= radius (cada tramo por separado no puede pasar de radius).
    """
    out = reach_fn(G, n, radius, weight)
    back = reach_fn(rev, n, radius, weight)
    round_trip = sum(1 for v, c in out.items() if v in back and c + back[v] <= radius + 1e-9)
    return {"out": len(out), "in": len(back), "round_trip": round_trip}


def isolation_index(
    G,
    radius: float = 1500.0,
    n_origins: int = 300,
    seed: int = SEED,
    weight: str = "effort",
    baseline: str = "length",
    reach_fn=None,
    primary: str = "round_trip",
) -> pd.DataFrame:
    """Índice de aislamiento por origen: ``1 - alcanzados_con_esfuerzo / alcanzados_con_distancia``.

    Columnas ``isolation_out``, ``isolation_in`` e ``isolation_round_trip`` (ver el docstring
    del módulo); ``isolation`` es una copia de la de ``primary`` (por defecto ``round_trip``)
    y es la que usan ``summarize_by_cell`` y ``plot_isolation``.

    ``reach_fn(G, source, radius, weight) -> dict`` con los nodos alcanzables y su coste
    (clave = nodo). Se llama también con el grafo invertido (``G.reverse``) para el sentido
    ``in``.
    """
    if primary not in DIRECTIONS:
        raise ValueError(f"primary debe ser uno de {DIRECTIONS} (recibido: {primary!r})")
    reach_fn = reach_fn or _nx_reach
    rev = G.reverse(copy=False)
    rng = random.Random(seed)
    nodes = list(G.nodes)
    origins = rng.sample(nodes, min(n_origins, len(nodes)))
    rows = []
    for n in origins:
        by_length = _reach_sizes(G, rev, n, radius, baseline, reach_fn)
        by_effort = _reach_sizes(G, rev, n, radius, weight, reach_fn)
        d = G.nodes[n]
        row = {
            "node": n,
            "x": d["x"],
            "y": d["y"],
            "elevation": d.get("elevation", float("nan")),
        }
        for k in DIRECTIONS:
            row[f"reach_length_{k}"] = by_length[k]
            row[f"reach_effort_{k}"] = by_effort[k]
            row[f"isolation_{k}"] = 1.0 - by_effort[k] / by_length[k] if by_length[k] else 0.0
        row["isolation"] = row[f"isolation_{primary}"]
        rows.append(row)
    return pd.DataFrame(rows)


def summarize_by_cell(df: pd.DataFrame, cell: float = 0.01, min_nodes: int = 3) -> pd.DataFrame:
    """Agrupa los orígenes en celdas de ``cell`` grados (~1 km) y ordena por aislamiento medio."""
    d = df.copy()
    d["cx"] = (d["x"] // cell) * cell
    d["cy"] = (d["y"] // cell) * cell
    g = (
        d.groupby(["cx", "cy"])
        .agg(n=("isolation", "size"), isolation=("isolation", "mean"),
             elevation=("elevation", "mean"))
        .reset_index()
    )
    return g[g["n"] >= min_nodes].sort_values("isolation", ascending=False).reset_index(drop=True)


def plot_isolation(df: pd.DataFrame, path, title: str = "Índice de aislamiento por pendiente"):
    """Dispersión de orígenes coloreados por índice de aislamiento (figura rápida de control)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 7))
    sc = ax.scatter(df["x"], df["y"], c=df["isolation"], s=8, cmap="viridis")
    fig.colorbar(sc, ax=ax, label="aislamiento (0 = sin efecto de la pendiente)")
    ax.set_xlabel("longitud")
    ax.set_ylabel("latitud")
    ax.set_title(title)
    ax.set_aspect(1 / math.cos(math.radians(28)))
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# --- 2. Ruta más corta frente a ruta de menor esfuerzo ------------------------------------

def _haversine_m(x1, y1, x2, y2) -> float:
    r = 6371000.0
    p1, p2 = math.radians(y1), math.radians(y2)
    dphi = p2 - p1
    dl = math.radians(x2 - x1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _path_total(G, path, select: str, report: str) -> float:
    """Suma de ``report`` a lo largo del camino, eligiendo en cada tramo la arista paralela
    que minimiza ``select`` (es la que usaría un algoritmo con ese peso)."""
    total = 0.0
    for u, v in zip(path[:-1], path[1:]):
        best = min(G[u][v].values(), key=lambda d: d[select])
        total += best[report]
    return total


def route_comparison(
    G,
    n_pairs: int = 200,
    seed: int = SEED,
    min_dist: float = 500.0,
    short: str = "length",
    effort: str = "effort",
    route_fn=None,
    pairs=None,
) -> pd.DataFrame:
    """Compara, por par origen-destino, la ruta más corta con la de menor esfuerzo.

    ``route_fn(G, source, target, weight) -> lista de nodos | None``. Con un RouteResult de
    vuestros algoritmos: ``lambda G, s, t, w: dijkstra(G, s, t, w).path or None``.
    ``pairs``: lista opcional de (origen, destino) para fijar los pares (útil en tests).
    """
    route_fn = route_fn or _nx_route
    rng = random.Random(seed)
    nodes = list(G.nodes)
    rows = []

    def candidates():
        if pairs is not None:
            yield from pairs
            return
        for _ in range(n_pairs * 20):
            yield rng.sample(nodes, 2)

    for s, t in candidates():
        if pairs is None:
            if len(rows) >= n_pairs:
                break
            straight = _haversine_m(G.nodes[s]["x"], G.nodes[s]["y"],
                                    G.nodes[t]["x"], G.nodes[t]["y"])
            if straight < min_dist:
                continue
        else:
            straight = _haversine_m(G.nodes[s]["x"], G.nodes[s]["y"],
                                    G.nodes[t]["x"], G.nodes[t]["y"])
        p_short = route_fn(G, s, t, short)
        p_eff = route_fn(G, s, t, effort)
        if not p_short or not p_eff:
            continue
        len_short = _path_total(G, p_short, short, "length")
        eff_short = _path_total(G, p_short, short, effort)
        len_eff = _path_total(G, p_eff, effort, "length")
        eff_eff = _path_total(G, p_eff, effort, effort)
        rows.append({
            "source": s, "target": t, "straight_m": straight,
            "length_short": len_short, "effort_short": eff_short,
            "length_effort_route": len_eff, "effort_effort_route": eff_eff,
            "extra_effort_pct": 100.0 * (eff_short / eff_eff - 1.0) if eff_eff else 0.0,
            "extra_length_pct": 100.0 * (len_eff / len_short - 1.0) if len_short else 0.0,
        })
    return pd.DataFrame(rows)


def summarize_routes(df: pd.DataFrame) -> pd.DataFrame:
    """Media, mediana y percentil 90 de los sobrecostes (para la tabla de la memoria)."""
    cols = ["extra_effort_pct", "extra_length_pct"]
    return df[cols].agg(["mean", "median", lambda s: s.quantile(0.9)]).rename(
        index={"<lambda>": "p90"}
    )


# --- Ejecución ----------------------------------------------------------------------------

def main() -> None:
    import argparse

    p = argparse.ArgumentParser(description="Análisis de zonas aisladas por pendiente.")
    p.add_argument("--mode", choices=["walk", "bike"], default="walk")
    p.add_argument("--radius", type=float, default=1500.0, help="presupuesto en metros")
    p.add_argument("--origins", type=int, default=300)
    p.add_argument("--pairs", type=int, default=200)
    p.add_argument("--primary", choices=DIRECTIONS, default="round_trip",
                   help="sentido que va a la columna 'isolation' (y a las figuras)")
    p.add_argument("--algo", choices=["networkx", "dijkstra"], default="networkx",
                   help="algoritmo de caminos mínimos para route_comparison")
    a = p.parse_args()

    from src.data.weights import prepare_graph

    G = prepare_graph(a.mode)
    RESULTS_DIR.mkdir(exist_ok=True)

    route_fn = None
    if a.algo == "dijkstra":
        from src.algorithms.dijkstra import dijkstra

        def route_fn(G_, s, t, w):
            return dijkstra(G_, s, t, w).path or None

    iso = isolation_index(G, a.radius, a.origins, primary=a.primary)
    iso.to_csv(RESULTS_DIR / f"isolation_{a.mode}.csv", index=False)
    summarize_by_cell(iso).to_csv(RESULTS_DIR / f"isolation_cells_{a.mode}.csv", index=False)
    plot_isolation(iso, RESULTS_DIR / f"isolation_{a.mode}.png")
    print(iso[[f"isolation_{k}" for k in DIRECTIONS]].describe().round(3))

    cmp_ = route_comparison(G, a.pairs, route_fn=route_fn)
    cmp_.to_csv(RESULTS_DIR / f"route_comparison_{a.mode}.csv", index=False)
    print(summarize_routes(cmp_).round(2))


if __name__ == "__main__":
    main()
