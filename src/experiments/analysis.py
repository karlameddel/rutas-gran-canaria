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
   Un origen solo es ``valid`` si alcanza al menos ``min_reach`` nodos con el presupuesto de
   distancia: en puntos aislados (final de una carretera rural) el cociente sale de muy pocos
   nodos y es más ruido que señal. Los resúmenes solo usan los orígenes válidos.
2. ``route_comparison``: en pares origen-destino a distancia de peatón/ciclista (entre
   ``min_dist`` y ``max_dist`` en línea recta), cuánto esfuerzo extra cuesta la ruta más corta
   frente a la de menor esfuerzo, y cuánta distancia extra tiene la ruta de menor esfuerzo.

Resúmenes para la memoria: por celdas (``summarize_by_cell``), por bandas de altitud
(``summarize_by_elevation``) y sensibilidad al radio (``radius_sensitivity``).

Por defecto usa NetworkX para los caminos mínimos. Para usar vuestros algoritmos, pasad
``reach_fn`` / ``route_fn`` (ver las firmas más abajo).

Uso (desde la raíz del repo, con el grafo ya preparado):

    python -m src.experiments.analysis --mode walk
    python -m src.experiments.analysis --mode walk --zone laspalmas --radii 500 1000 1500 3000
    python -m src.experiments.analysis --mode walk --seeds 42 43 44 --algo dijkstra

Con varias semillas (``--seeds``) se repite todo con orígenes y pares distintos y se resume la
variación entre semillas (media, desviación típica, mínimo y máximo).
"""
from __future__ import annotations

import math
import random
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd

from src.config import SEED

RESULTS_DIR = Path(__file__).resolve().parents[2] / "results"
DATA_DIR = Path(__file__).resolve().parents[2] / "data"

# Zonas de estudio. Cada valor puede ser:
#   * None: toda la isla;
#   * una tupla (lon_min, lat_min, lon_max, lat_max);
#   * un texto: el límite administrativo de OSM con ese nombre (``ox.geocode_to_gdf``).
#     La primera vez se descarga y se guarda en data/zona_<nombre>.geojson; después se lee
#     de ahí, así que todas usamos el mismo polígono.
# Las Palmas: límite del MUNICIPIO. Un rectángulo dejaba fuera el 25 % de sus nodos
# (Tamaraceite al oeste, Marzagán al sur), justo la parte alta, y sesgaba el índice a la baja.
ZONES = {
    "isla": None,
    "laspalmas": "Las Palmas de Gran Canaria, Spain",
}
MIN_REACH = 20                              # nodos mínimos alcanzables para que un origen cuente
MAX_DIST = {"walk": 3000.0, "bike": 8000.0}  # m en línea recta, pares de route_comparison
ELEVATION_BANDS = (0.0, 50.0, 200.0, 500.0, 1000.0)  # límites inferiores de cada banda (m)


# --- Utilidades ---------------------------------------------------------------------------

def _nx_reach(G, source, radius, weight) -> dict:
    """Nodos alcanzables con coste <= radius: {nodo: coste}. Firma de ``reach_fn``."""
    return nx.single_source_dijkstra_path_length(G, source, cutoff=radius, weight=weight)


def _nx_route(G, source, target, weight):
    """Camino mínimo como lista de nodos, o None si no hay. Firma de ``route_fn``."""
    try:
        return nx.shortest_path(G, source, target, weight=weight)
    except nx.NetworkXNoPath:
        return None


def load_zone(name: str):
    """Devuelve la zona ``name`` de ``ZONES`` lista para ``isolation_index(zone=...)``.

    Para una zona con nombre de OSM devuelve un polígono de shapely (lon/lat, EPSG:4326),
    leído de ``data/zona_<name>.geojson`` o, si no existe, descargado y guardado ahí.
    """
    if name not in ZONES:
        raise ValueError(f"Zona desconocida {name!r}; opciones: {list(ZONES)}")
    spec = ZONES[name]
    if spec is None or isinstance(spec, tuple):
        return spec
    import geopandas as gpd

    path = DATA_DIR / f"zona_{name}.geojson"
    if path.exists():
        gdf = gpd.read_file(path)
    else:
        import osmnx as ox

        gdf = ox.geocode_to_gdf(spec)[["geometry"]]
        DATA_DIR.mkdir(exist_ok=True)
        gdf.to_file(path, driver="GeoJSON")
    gdf = gdf.to_crs(4326)
    geoms = gdf.geometry
    return geoms.union_all() if hasattr(geoms, "union_all") else geoms.unary_union


def _inside(zone, xs, ys) -> np.ndarray:
    """Máscara booleana de los puntos (lon, lat) dentro de ``zone``.

    ``zone``: None (todo), tupla (lon_min, lat_min, lon_max, lat_max), función
    ``f(xs, ys) -> máscara`` o geometría de shapely (polígono o multipolígono).
    """
    xs = np.asarray(xs, dtype=float)
    ys = np.asarray(ys, dtype=float)
    if zone is None:
        return np.ones(xs.shape, dtype=bool)
    if isinstance(zone, tuple):
        x0, y0, x1, y1 = zone
        return (xs >= x0) & (xs <= x1) & (ys >= y0) & (ys <= y1)
    if callable(zone):
        return np.asarray(zone(xs, ys), dtype=bool)
    import shapely

    if hasattr(shapely, "contains_xy"):          # shapely >= 2.0
        return np.asarray(shapely.contains_xy(zone, xs, ys), dtype=bool)
    from shapely.geometry import Point             # shapely 1.x (más lento)
    return np.array([zone.contains(Point(x, y)) for x, y in zip(xs, ys)], dtype=bool)


def _nodes_in(G, zone) -> list:
    """Nodos de ``G`` dentro de ``zone`` (ver ``_inside``); todos si es None."""
    nodes = list(G.nodes)
    if zone is None:
        return nodes
    mask = _inside(zone, [G.nodes[n]["x"] for n in nodes], [G.nodes[n]["y"] for n in nodes])
    return [n for n, keep in zip(nodes, mask) if keep]


def _valid(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["valid"]] if "valid" in df else df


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
    n_origins: int = 1000,
    seed: int = SEED,
    weight: str = "effort",
    baseline: str = "length",
    reach_fn=None,
    primary: str = "round_trip",
    zone=None,
    min_reach: int = MIN_REACH,
) -> pd.DataFrame:
    """Índice de aislamiento por origen: ``1 - alcanzados_con_esfuerzo / alcanzados_con_distancia``.

    Columnas ``isolation_out``, ``isolation_in`` e ``isolation_round_trip`` (ver el docstring
    del módulo); ``isolation`` es una copia de la de ``primary`` (por defecto ``round_trip``)
    y es la que usan los resúmenes y la figura. ``valid`` indica si el origen alcanza al menos
    ``min_reach`` nodos con el presupuesto de distancia (en el sentido ``primary``).

    ``zone`` limita los orígenes a una zona (ver ``_inside`` y ``load_zone``); los caminos
    pueden salir de ella. Con la misma ``seed`` y el mismo grafo, los orígenes son los mismos
    para cualquier ``radius``.

    ``reach_fn(G, source, radius, weight) -> dict`` con los nodos alcanzables y su coste
    (clave = nodo). Se llama también con el grafo invertido (``G.reverse``) para el sentido
    ``in``.
    """
    if primary not in DIRECTIONS:
        raise ValueError(f"primary debe ser uno de {DIRECTIONS} (recibido: {primary!r})")
    reach_fn = reach_fn or _nx_reach
    rev = G.reverse(copy=False)
    rng = random.Random(seed)
    nodes = _nodes_in(G, zone)
    if not nodes:
        raise ValueError("No hay nodos dentro de la zona indicada.")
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
        row["valid"] = by_length[primary] >= min_reach
        rows.append(row)
    return pd.DataFrame(rows)


def summarize_by_cell(df: pd.DataFrame, cell: float = 0.01, min_nodes: int = 3) -> pd.DataFrame:
    """Agrupa los orígenes válidos en celdas de ``cell`` grados (~1 km) y ordena por
    aislamiento medio. ``cx``, ``cy`` son la esquina inferior izquierda de la celda."""
    d = _valid(df).copy()
    d["cx"] = (d["x"] // cell) * cell
    d["cy"] = (d["y"] // cell) * cell
    g = (
        d.groupby(["cx", "cy"])
        .agg(n=("isolation", "size"), isolation=("isolation", "mean"),
             elevation=("elevation", "mean"))
        .reset_index()
    )
    return g[g["n"] >= min_nodes].sort_values("isolation", ascending=False).reset_index(drop=True)


def _elevation_band(elevation: pd.Series, bands=ELEVATION_BANDS) -> pd.Series:
    """Banda de altitud de cada valor. ``bands`` son los límites inferiores; la última banda
    no tiene techo y lo que quede por debajo del primero (ruido del MDT) va a la primera."""
    edges = [-math.inf, *bands[1:], math.inf]
    labels = [f"{int(lo)}-{int(hi)} m" for lo, hi in zip(bands[:-1], bands[1:])]
    labels.append(f">= {int(bands[-1])} m")
    return pd.cut(elevation, edges, labels=labels, right=False)


def summarize_by_elevation(df: pd.DataFrame, bands=ELEVATION_BANDS) -> pd.DataFrame:
    """Aislamiento de los orígenes válidos por bandas de altitud (tabla para la memoria)."""
    d = _valid(df).copy()
    d["banda"] = _elevation_band(d["elevation"], bands)
    out = (
        d.groupby("banda", observed=False)["isolation"]
        .agg(n="size", media="mean", mediana="median", p75=lambda s: s.quantile(0.75))
        .reset_index()
    )
    return out


def summarize_excluded(df: pd.DataFrame, bands=ELEVATION_BANDS) -> pd.DataFrame:
    """Cuántos orígenes deja fuera el filtro ``valid`` en cada banda de altitud.

    Los orígenes con pocos nodos alcanzables (finales de carreteras rurales) son a la vez
    los más aislados: hay que decir en la memoria cuántos se excluyen y dónde.
    """
    d = df.copy()
    d["banda"] = _elevation_band(d["elevation"], bands)
    d["excluido"] = ~d["valid"] if "valid" in d else False
    out = (
        d.groupby("banda", observed=False)["excluido"]
        .agg(origenes="size", excluidos="sum")
        .reset_index()
    )
    out["excluidos"] = out["excluidos"].astype(int)
    out["pct_excluidos"] = 100.0 * out["excluidos"] / out["origenes"].where(out["origenes"] > 0)
    return out


def radius_sensitivity(G, radii=(500.0, 1000.0, 1500.0, 3000.0), **kwargs) -> pd.DataFrame:
    """Repite ``isolation_index`` con varios radios (mismos orígenes) y resume cada uno.

    ``kwargs`` se pasan a ``isolation_index`` (``n_origins``, ``zone``, ``seed``...).
    Devuelve una fila por radio con el nº de orígenes válidos y la media, mediana y p75.
    """
    rows = []
    for r in radii:
        df = isolation_index(G, radius=r, **kwargs)
        v = _valid(df)["isolation"]
        rows.append({
            "radius": r,
            "origenes": len(df),
            "validos": int(len(v)),
            "media": float(v.mean()) if len(v) else float("nan"),
            "mediana": float(v.median()) if len(v) else float("nan"),
            "p75": float(v.quantile(0.75)) if len(v) else float("nan"),
        })
    return pd.DataFrame(rows)


def plot_isolation(df: pd.DataFrame, path, title: str = "Índice de aislamiento por pendiente"):
    """Orígenes coloreados por índice de aislamiento; los no válidos, en gris."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 7))
    if "valid" in df:
        bad = df[~df["valid"]]
        ax.scatter(bad["x"], bad["y"], s=6, c="lightgrey", marker="x",
                   label=f"pocos nodos alcanzables ({len(bad)})")
    good = _valid(df)
    sc = ax.scatter(good["x"], good["y"], c=good["isolation"], s=8, cmap="viridis")
    fig.colorbar(sc, ax=ax, label="aislamiento (0 = sin efecto de la pendiente)")
    if "valid" in df and (~df["valid"]).any():
        ax.legend(loc="lower left", fontsize=8)
    ax.set_xlabel("longitud")
    ax.set_ylabel("latitud")
    ax.set_title(title)
    ax.set_aspect(1 / math.cos(math.radians(28)))
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# --- 2. Ruta más corta frente a ruta de menor esfuerzo ------------------------------------

def _haversine_m(x1, y1, x2, y2):
    """Distancia en metros; ``x2``/``y2`` pueden ser arrays (numpy)."""
    r = 6371000.0
    p1, p2 = np.radians(y1), np.radians(y2)
    dphi = p2 - p1
    dl = np.radians(np.asarray(x2) - x1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    out = 2 * r * np.arcsin(np.sqrt(a))
    return float(out) if np.ndim(out) == 0 else out


def sample_pairs(G, n_pairs, seed=SEED, min_dist=500.0, max_dist=None, zone=None) -> list:
    """Pares (origen, destino) con distancia en línea recta entre ``min_dist`` y ``max_dist``.

    El origen sale de ``zone`` (o de todo el grafo); el destino, de cualquier nodo a la
    distancia pedida. Sin ``max_dist`` los pares pueden estar a decenas de km, lo que no tiene
    sentido a pie.
    """
    rng = random.Random(seed)
    nodes = list(G.nodes)
    xs = np.array([G.nodes[n]["x"] for n in nodes], dtype=float)
    ys = np.array([G.nodes[n]["y"] for n in nodes], dtype=float)
    sources = _nodes_in(G, zone)
    hi = math.inf if max_dist is None else max_dist
    pairs = []
    for _ in range(n_pairs * 20):
        if len(pairs) >= n_pairs:
            break
        s = rng.choice(sources)
        d = _haversine_m(G.nodes[s]["x"], G.nodes[s]["y"], xs, ys)
        idx = np.flatnonzero((d >= min_dist) & (d <= hi))
        if idx.size:
            pairs.append((s, nodes[int(idx[rng.randrange(idx.size)])]))
    return pairs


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
    max_dist: float | None = None,
    short: str = "length",
    effort: str = "effort",
    route_fn=None,
    pairs=None,
    zone=None,
) -> pd.DataFrame:
    """Compara, por par origen-destino, la ruta más corta con la de menor esfuerzo.

    Los pares se sortean con ``sample_pairs`` (``min_dist``, ``max_dist``, ``zone``), salvo
    que se pasen en ``pairs``. Los pares sin camino se descartan, así que puede haber menos
    filas que ``n_pairs``.

    ``route_fn(G, source, target, weight) -> lista de nodos | None``. Con un RouteResult de
    vuestros algoritmos: ``lambda G, s, t, w: dijkstra(G, s, t, w).path or None``.
    """
    route_fn = route_fn or _nx_route
    if pairs is None:
        pairs = sample_pairs(G, n_pairs, seed, min_dist, max_dist, zone)
    rows = []
    for s, t in pairs:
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
            "same_route": list(p_short) == list(p_eff),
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


# --- Varias semillas -----------------------------------------------------------------------

def summarize_seeds(runs) -> pd.DataFrame:
    """Una fila por semilla con los números principales. ``runs``: [(seed, iso, cmp_)]."""
    rows = []
    for seed, iso, cmp_ in runs:
        v = _valid(iso)["isolation"]
        row = {
            "seed": seed,
            "origenes": len(iso),
            "validos": int(len(v)),
            "aislamiento_media": float(v.mean()) if len(v) else float("nan"),
            "aislamiento_mediana": float(v.median()) if len(v) else float("nan"),
            "aislamiento_p75": float(v.quantile(0.75)) if len(v) else float("nan"),
        }
        if cmp_ is not None and not cmp_.empty:
            row.update({
                "pares": len(cmp_),
                "misma_ruta_pct": 100.0 * float(cmp_["same_route"].mean()),
                "esfuerzo_extra_media": float(cmp_["extra_effort_pct"].mean()),
                "esfuerzo_extra_p90": float(cmp_["extra_effort_pct"].quantile(0.9)),
                "distancia_extra_media": float(cmp_["extra_length_pct"].mean()),
            })
        rows.append(row)
    return pd.DataFrame(rows)


def spread(df: pd.DataFrame, by=None) -> pd.DataFrame:
    """Media, desviación típica, mínimo y máximo de las columnas numéricas entre semillas.

    Con ``by`` (p. ej. "banda") se agrupa antes; sin ``by`` resume la tabla entera.
    """
    num = df.drop(columns=["seed"], errors="ignore")
    if by is None:
        return num.select_dtypes("number").agg(["mean", "std", "min", "max"]).T
    return (
        num.groupby(by, observed=False)
        .agg(["mean", "std", "min", "max"])
    )


def algorithm_functions(algo: str):
    """(reach_fn, route_fn) para ``--algo``: None, None con NetworkX (por defecto)."""
    if algo == "networkx":
        return None, None
    if algo != "dijkstra":
        raise ValueError(f"algo desconocido: {algo!r}")
    from src.algorithms.dijkstra import dijkstra
    from src.algorithms.isochrones import dijkstra_reach

    def route_fn(G_, s, t, w):
        return dijkstra(G_, s, t, w).path or None

    return dijkstra_reach, route_fn


# --- Ejecución ----------------------------------------------------------------------------

def _run_one(G, a, seed, zone, tag, reach_fn, route_fn, max_dist, verbose):
    """Aislamiento y rutas con una semilla; guarda los CSV con la etiqueta ``tag``."""
    iso = isolation_index(G, a.radius, a.origins, seed, primary=a.primary, zone=zone,
                          min_reach=a.min_reach, reach_fn=reach_fn)
    iso.to_csv(RESULTS_DIR / f"isolation_{tag}.csv", index=False)
    summarize_by_cell(iso).to_csv(RESULTS_DIR / f"isolation_cells_{tag}.csv", index=False)
    by_elev = summarize_by_elevation(iso)
    by_elev.to_csv(RESULTS_DIR / f"isolation_elevation_{tag}.csv", index=False)
    excluded = summarize_excluded(iso)
    excluded.to_csv(RESULTS_DIR / f"isolation_excluded_{tag}.csv", index=False)
    plot_isolation(iso, RESULTS_DIR / f"isolation_{tag}.png",
                   title=f"Aislamiento por pendiente ({a.mode}, {a.zone}, R = {a.radius:g} m)")
    cmp_ = route_comparison(G, a.pairs, seed, min_dist=500.0, max_dist=max_dist,
                            route_fn=route_fn, zone=zone)
    cmp_.to_csv(RESULTS_DIR / f"route_comparison_{tag}.csv", index=False)

    if verbose:
        print(f"Orígenes: {len(iso)}  válidos: {int(iso['valid'].sum())} "
              f"(>= {a.min_reach} nodos alcanzables)")
        print("\nOrígenes excluidos por pocos nodos alcanzables, por altitud:")
        print(excluded.round(1).to_string(index=False))
        print(_valid(iso)[[f"isolation_{k}" for k in DIRECTIONS]].describe().round(3))
        print("\nPor bandas de altitud:")
        print(by_elev.round(3).to_string(index=False))
        if cmp_.empty:
            print("\nRutas: ningún par con camino; revisad --max-dist y la zona.")
        else:
            print(f"\nRutas: {len(cmp_)} pares entre 500 y {max_dist:g} m en línea recta "
                  f"({cmp_['same_route'].mean():.1%} con la misma ruta)")
            print(summarize_routes(cmp_).round(2))
    return iso, cmp_


def main() -> None:
    import argparse

    p = argparse.ArgumentParser(description="Análisis de zonas aisladas por pendiente.")
    p.add_argument("--mode", choices=["walk", "bike"], default="walk")
    p.add_argument("--zone", choices=list(ZONES), default="isla",
                   help="zona de los orígenes (los caminos pueden salir de ella)")
    p.add_argument("--radius", type=float, default=1500.0, help="presupuesto en metros")
    p.add_argument("--origins", type=int, default=1000)
    p.add_argument("--min-reach", type=int, default=MIN_REACH,
                   help="nodos mínimos alcanzables para que un origen cuente")
    p.add_argument("--pairs", type=int, default=200)
    p.add_argument("--max-dist", type=float, default=None,
                   help="distancia máxima en línea recta de los pares (m); "
                        "por defecto 3000 a pie y 8000 en bici")
    p.add_argument("--primary", choices=DIRECTIONS, default="round_trip",
                   help="sentido que va a la columna 'isolation' (y a las figuras)")
    p.add_argument("--algo", choices=["networkx", "dijkstra"], default="networkx",
                   help="algoritmo de caminos mínimos: dijkstra usa dijkstra_reach "
                        "(isócronas) para el aislamiento y dijkstra para route_comparison")
    p.add_argument("--radii", type=float, nargs="+", default=None,
                   help="radios para el análisis de sensibilidad (p. ej. 500 1000 1500 3000); "
                        "se calcula con la primera semilla")
    p.add_argument("--seeds", type=int, nargs="+", default=[SEED],
                   help="semillas para orígenes y pares (p. ej. 42 43 44); "
                        f"por defecto {SEED}")
    a = p.parse_args()

    from src.data.weights import prepare_graph

    G = prepare_graph(a.mode)
    RESULTS_DIR.mkdir(exist_ok=True)
    zone = load_zone(a.zone)
    tag = f"{a.mode}_{a.zone}"
    max_dist = a.max_dist if a.max_dist is not None else MAX_DIST[a.mode]
    reach_fn, route_fn = algorithm_functions(a.algo)
    several = len(a.seeds) > 1

    runs = []
    for seed in a.seeds:
        if several:
            print(f"\n===== Semilla {seed} =====")
        run_tag = f"{tag}_s{seed}" if several else tag
        iso, cmp_ = _run_one(G, a, seed, zone, run_tag, reach_fn, route_fn, max_dist,
                             verbose=True)
        runs.append((seed, iso, cmp_))

    if a.radii:
        sens = radius_sensitivity(G, a.radii, n_origins=a.origins, seed=a.seeds[0],
                                  primary=a.primary, zone=zone, min_reach=a.min_reach,
                                  reach_fn=reach_fn)
        sens.to_csv(RESULTS_DIR / f"isolation_radius_{tag}.csv", index=False)
        print(f"\nSensibilidad al radio (semilla {a.seeds[0]}):")
        print(sens.round(3).to_string(index=False))

    if several:
        per_seed = summarize_seeds(runs)
        per_seed.to_csv(RESULTS_DIR / f"seeds_{tag}.csv", index=False)
        bands = pd.concat(
            [summarize_by_elevation(iso).assign(seed=seed) for seed, iso, _ in runs],
            ignore_index=True,
        )
        bands.to_csv(RESULTS_DIR / f"seeds_elevation_{tag}.csv", index=False)
        print(f"\n===== Resumen de {len(a.seeds)} semillas =====")
        print(per_seed.round(3).to_string(index=False))
        print("\nVariación entre semillas:")
        print(spread(per_seed).round(3).to_string())
        print("\nAislamiento medio por banda de altitud (media, desviación, mín., máx.):")
        print(spread(bands[["banda", "media"]], by="banda").round(3).to_string())


if __name__ == "__main__":
    main()
