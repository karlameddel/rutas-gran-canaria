"""Elevación, pendiente y modelo de esfuerzo.

Flujo: MDT (GeoTIFF) -> elevación de cada nodo -> pendiente de cada arista dirigida
-> atributo ``effort`` (esfuerzo en "metros equivalentes en llano").

``effort = length * factor(pendiente, modo)``:

* factor = 1 en llano, > 1 en subida y < 1 en bajadas suaves.
* Nunca baja de ``EFFORT_MIN_FACTOR[modo]``, así que ``effort >= EFFORT_MIN_FACTOR * length``.
  Por eso la heurística de A* (distancia en línea recta * EFFORT_MIN_FACTOR) es admisible
  con ``weight="effort"``.

Modelos:

* ``walk``: coste energético de caminar en pendiente de Minetti et al. (2002), normalizado
  por el coste en llano. Verificad la referencia antes de citarla en la memoria.
* ``bike``: modelo simplificado PROPIO (parámetros más abajo). No procede de ninguna
  referencia: hay que justificarlo y hacer un análisis de sensibilidad en la memoria.

Este módulo no importa osmnx ni rasterio al cargarse: rasterio solo se necesita al leer el MDT.
"""
from __future__ import annotations

import math
from pathlib import Path

import networkx as nx
import numpy as np

# --- Parámetros ---------------------------------------------------------------------------

MAX_GRADE = 0.30             # pendiente máxima (30 %). Más allá suele ser ruido del MDT.
SMOOTH_MAX_DISTANCE = 30.0   # m. El suavizado solo promedia con vecinos a esta distancia o menos.
MIN_VALID_ELEVATION = -100.0  # m. Fuera de [MIN, MAX] se considera valor inválido (nodata).
MAX_VALID_ELEVATION = 3000.0  # m. (el techo de Gran Canaria es ~1950 m)

_MINETTI_FLAT = 2.5          # J/(kg·m) en llano (término independiente del polinomio)
_MINETTI_RANGE = 0.45        # rango de validez del polinomio (pendiente de -45 % a +45 %)

# Bici (modelo propio simplificado, a calibrar y justificar). El análisis de sensibilidad
# (src/experiments/sensitivity.py) prueba otros valores pasando ``bike_params``.
BIKE_PARAMS = {
    "up": 35.0,     # cada 1 % de subida suma 0,35 al factor (5 % -> x2,75)
    "down": 15.0,   # cada 1 % de bajada resta 0,15 al factor...
    "floor": 0.4,   # ...hasta un suelo (frenado, pedaleo parcial)
}
_BIKE_UP = BIKE_PARAMS["up"]
_BIKE_DOWN = BIKE_PARAMS["down"]
_BIKE_FLOOR = BIKE_PARAMS["floor"]


# --- Modelo de esfuerzo -------------------------------------------------------------------

def minetti_walk_cost(grade):
    """Coste energético de caminar, J/(kg·m), en función de la pendiente (fracción).

    Polinomio de Minetti et al. (2002), válido para pendientes entre -0,45 y 0,45.
    """
    i = np.clip(np.asarray(grade, dtype=float), -_MINETTI_RANGE, _MINETTI_RANGE)
    return 280.5 * i**5 - 58.7 * i**4 - 76.8 * i**3 + 51.9 * i**2 + 19.6 * i + _MINETTI_FLAT


def _walk_factor(g):
    return minetti_walk_cost(g) / _MINETTI_FLAT


def bike_params(overrides: dict | None = None) -> dict:
    """Parámetros del modelo de bici: los de ``BIKE_PARAMS`` con ``overrides`` encima.

    Exige ``up >= 0``, ``down >= 0`` y ``0 < floor <= 1`` (el llano siempre vale 1).
    """
    unknown = set(overrides or {}) - set(BIKE_PARAMS)
    if unknown:
        raise ValueError(f"Parámetros de bici desconocidos: {sorted(unknown)}")
    p = {**BIKE_PARAMS, **(overrides or {})}
    if p["up"] < 0 or p["down"] < 0 or not 0 < p["floor"] <= 1:
        raise ValueError(f"Parámetros de bici fuera de rango: {p}")
    return p


def _bike_factor(g, params: dict | None = None):
    p = bike_params(params)
    g = np.asarray(g, dtype=float)
    return np.where(g >= 0, 1.0 + p["up"] * g, np.maximum(p["floor"], 1.0 + p["down"] * g))


_FACTORS = {"walk": _walk_factor, "bike": _bike_factor}


def effort_factor(grade, mode: str, max_grade: float = MAX_GRADE, params: dict | None = None):
    """Factor de esfuerzo (1 = llano) para una pendiente o un array de pendientes.

    La pendiente se recorta a [-max_grade, max_grade] antes de evaluar el modelo.
    ``params`` cambia los parámetros del modelo de bici (ver ``bike_params``); el modelo a
    pie es el de la bibliografía y no admite parámetros.
    """
    if mode not in _FACTORS:
        raise ValueError(f"mode debe ser 'walk' o 'bike' (recibido: {mode!r})")
    if params and mode != "bike":
        raise ValueError("Solo el modelo de bici admite parámetros.")
    g = np.clip(np.asarray(grade, dtype=float), -max_grade, max_grade)
    f = _bike_factor(g, params) if mode == "bike" else _walk_factor(g)
    return float(f) if np.ndim(f) == 0 else f


# Derivada del polinomio de Minetti: 5*280.5 i^4 - 4*58.7 i^3 - 3*76.8 i^2 + 2*51.9 i + 19.6
_MINETTI_DERIVATIVE = [5 * 280.5, -4 * 58.7, -3 * 76.8, 2 * 51.9, 19.6]


def _walk_min_factor(max_grade: float) -> float:
    """Mínimo EXACTO del factor a pie en [-max_grade, max_grade].

    Un polinomio continuo alcanza su mínimo en un extremo del intervalo o en una raíz real de
    su derivada, así que basta evaluar esos candidatos.
    """
    limit = min(max_grade, _MINETTI_RANGE)
    candidates = [-limit, limit]
    for root in np.roots(_MINETTI_DERIVATIVE):
        if abs(root.imag) < 1e-12 and -limit <= root.real <= limit:
            candidates.append(root.real)
    return float(np.min(_walk_factor(np.array(candidates))))


def _bike_min_factor(max_grade: float, params: dict | None = None) -> float:
    """Mínimo EXACTO del factor en bici: en subida el factor es >= 1; en bajada es
    max(suelo, 1 - down * |pendiente|), que es mínimo en la bajada más fuerte."""
    p = bike_params(params)
    return min(1.0, max(p["floor"], 1.0 - p["down"] * max_grade))


_MIN_FACTORS = {"walk": _walk_min_factor, "bike": _bike_min_factor}


def min_effort_factor(
    mode: str,
    max_grade: float = MAX_GRADE,
    margin: float = 1.0 - 1e-12,
    params: dict | None = None,
) -> float:
    """Cota inferior EXACTA de effort/length para el modo dado y ``max_grade``.

    Se calcula analíticamente (ver ``_walk_min_factor`` y ``_bike_min_factor``). El ``margin``
    solo absorbe el error de redondeo de coma flotante (1e-12 relativo). ``params``: ver
    ``effort_factor``.
    """
    if mode not in _MIN_FACTORS:
        raise ValueError(f"mode debe ser 'walk' o 'bike' (recibido: {mode!r})")
    if params and mode != "bike":
        raise ValueError("Solo el modelo de bici admite parámetros.")
    value = _bike_min_factor(max_grade, params) if mode == "bike" else _walk_min_factor(max_grade)
    return float(value * margin)


# Cota inferior de effort/length por modo (válida con MAX_GRADE por defecto).
# Si cambiáis max_grade, recalculadla con min_effort_factor(modo, max_grade).
EFFORT_MIN_FACTOR = {m: min_effort_factor(m) for m in _FACTORS}


# --- Lectura del MDT ----------------------------------------------------------------------

def _sample_one(dem_path, xs, ys):
    """Muestrea un GeoTIFF en las coordenadas (lon, lat). NaN si no cae dentro o es nodata."""
    import rasterio
    from rasterio.warp import transform

    xs = np.asarray(xs, dtype=float)
    ys = np.asarray(ys, dtype=float)
    out = np.full(xs.shape, np.nan)
    with rasterio.open(dem_path) as src:
        px, py = xs, ys
        if src.crs is not None and src.crs.to_epsg() != 4326:
            tx, ty = transform("EPSG:4326", src.crs, xs.tolist(), ys.tolist())
            px, py = np.asarray(tx), np.asarray(ty)
        b = src.bounds
        inside = (px >= b.left) & (px <= b.right) & (py >= b.bottom) & (py <= b.top)
        idx = np.flatnonzero(inside)
        if idx.size:
            vals = np.array([v[0] for v in src.sample(zip(px[idx], py[idx]))], dtype=float)
            if src.nodata is not None:
                vals[vals == src.nodata] = np.nan
            out[idx] = vals
    return out


def sample_dem(dem_paths, xs, ys) -> np.ndarray:
    """Elevación en cada punto, combinando uno o varios ficheros (hojas) del MDT."""
    if isinstance(dem_paths, (str, Path)):
        dem_paths = [dem_paths]
    xs = np.asarray(xs, dtype=float)
    ys = np.asarray(ys, dtype=float)
    out = np.full(xs.shape, np.nan)
    for p in dem_paths:
        vals = _sample_one(p, xs, ys)
        take = np.isnan(out) & np.isfinite(vals)
        out[take] = vals[take]
    out[(out < MIN_VALID_ELEVATION) | (out > MAX_VALID_ELEVATION)] = np.nan
    return out


# --- Elevación de nodos -------------------------------------------------------------------

def _is_missing(z) -> bool:
    return z is None or (isinstance(z, float) and math.isnan(z))


def fill_missing_elevations(G: nx.MultiDiGraph, max_iter: int = 50) -> nx.MultiDiGraph:
    """Rellena los nodos sin elevación con la media de sus vecinos (iterando hacia dentro)."""
    for _ in range(max_iter):
        missing = [n for n, z in G.nodes(data="elevation") if _is_missing(z)]
        if not missing:
            return G
        updates = {}
        for n in missing:
            zs = [G.nodes[m].get("elevation") for m in set(nx.all_neighbors(G, n))]
            zs = [z for z in zs if not _is_missing(z)]
            if zs:
                updates[n] = sum(zs) / len(zs)
        if not updates:
            break
        nx.set_node_attributes(G, updates, "elevation")
    still = [n for n, z in G.nodes(data="elevation") if _is_missing(z)]
    if still:
        raise ValueError(
            f"{len(still)} nodos sin elevación: ¿el MDT cubre toda la zona del grafo?"
        )
    return G


def _neighbour_distances(G: nx.MultiDiGraph, n) -> dict:
    """{vecino: longitud mínima de arista (m) entre n y ese vecino, en cualquier sentido}."""
    dist: dict = {}
    for adjacency in (G.succ[n], G.pred[n]):
        for m, parallel in adjacency.items():
            if m == n:
                continue
            length = min(d.get("length", math.inf) for d in parallel.values())
            dist[m] = min(dist.get(m, math.inf), length)
    return dist


def smooth_elevations(
    G: nx.MultiDiGraph,
    iterations: int = 1,
    max_distance: float | None = SMOOTH_MAX_DISTANCE,
) -> nx.MultiDiGraph:
    """Suaviza la elevación para reducir el ruido del MDT.

    Cada nodo pasa a ser la media de sí mismo y de sus vecinos **a ``max_distance`` metros o
    menos** (por la arista que los une). Los vecinos lejanos no cuentan: promediar con un nodo
    a 1,5 km puede invertir la pendiente de una arista corta (una cima que baja un 25 % hacia
    su vecino a 20 m pasaría a subir). Con ``max_distance=None`` se promedia con todos los
    vecinos (comportamiento antiguo, solo útil para comparar).

    El ruido del MDT se nota sobre todo en aristas cortas, que son justo las que se suavizan.
    Un nodo sin vecinos cercanos no cambia.
    """
    limit = math.inf if max_distance is None else max_distance
    near = {n: [m for m, d in _neighbour_distances(G, n).items() if d <= limit] for n in G.nodes}
    for _ in range(iterations):
        new = {}
        for n, neighbours in near.items():
            z0 = G.nodes[n]["elevation"]
            if neighbours:
                zs = [G.nodes[m]["elevation"] for m in neighbours]
                new[n] = (z0 + sum(zs)) / (1 + len(zs))
            else:
                new[n] = z0
        nx.set_node_attributes(G, new, "elevation")
    return G


def add_node_elevations(
    G: nx.MultiDiGraph,
    dem_paths,
    smooth_iterations: int = 1,
    smooth_max_distance: float | None = SMOOTH_MAX_DISTANCE,
):
    """Añade ``elevation`` (m, suavizada) y ``elevation_raw`` (m, sin suavizar) a cada nodo.

    ``elevation_raw`` permite comparar con y sin suavizado (``smoothing_report``) sin volver
    a leer el MDT.
    """
    nodes = list(G.nodes)
    xs = [G.nodes[n]["x"] for n in nodes]
    ys = [G.nodes[n]["y"] for n in nodes]
    elev = sample_dem(dem_paths, xs, ys)
    nx.set_node_attributes(G, {n: float(z) for n, z in zip(nodes, elev)}, "elevation")
    fill_missing_elevations(G)
    nx.set_node_attributes(G, {n: G.nodes[n]["elevation"] for n in nodes}, "elevation_raw")
    smooth_elevations(G, smooth_iterations, smooth_max_distance)
    return G


# --- Pendiente y esfuerzo por arista ------------------------------------------------------

def add_edge_grades(G: nx.MultiDiGraph, max_grade: float = MAX_GRADE) -> nx.MultiDiGraph:
    """Añade ``grade`` (fracción, con signo) a cada arista dirigida u->v.

    Positiva si se sube al ir de u a v. Se recorta a [-max_grade, max_grade].

    LIMITACIÓN: la pendiente sale solo de la elevación de los dos extremos de la arista. En
    aristas largas (el 16 % mide más de 200 m) promedia relieve intermedio (barrancos, lomas)
    que el modelo no ve. Anotadlo en la memoria.
    """
    for u, v, data in G.edges(data=True):
        length = data.get("length", 0.0)
        if length and length > 0:
            g = (G.nodes[v]["elevation"] - G.nodes[u]["elevation"]) / length
        else:
            g = 0.0
        data["grade"] = max(-max_grade, min(max_grade, g))
    return G


def add_edge_effort(
    G: nx.MultiDiGraph,
    mode: str,
    max_grade: float = MAX_GRADE,
    params: dict | None = None,
):
    """Añade ``effort`` = length * factor(grade) a cada arista (en metros equivalentes).

    Usa la ``grade`` ya guardada en las aristas, así que se puede recalcular con otros
    ``params`` (modelo de bici) sin volver a leer el MDT.
    """
    edges = [d for _, _, d in G.edges(data=True)]
    lengths = np.array([d["length"] for d in edges], dtype=float)
    grades = np.array([d["grade"] for d in edges], dtype=float)
    effort = lengths * effort_factor(grades, mode, max_grade, params)
    for d, e in zip(edges, effort):
        d["effort"] = float(e)
    return G


def _stats(g: np.ndarray) -> dict:
    g = np.abs(g)
    return {
        "aristas": int(g.size),
        "media_abs": float(g.mean()),
        "p50": float(np.percentile(g, 50)),
        "p90": float(np.percentile(g, 90)),
        "p99": float(np.percentile(g, 99)),
        "max": float(g.max()),
        "frac_sobre_10pct": float(np.mean(g > 0.10)),
        "frac_en_el_tope": float(np.mean(g >= MAX_GRADE - 1e-12)),
    }


def grade_stats(G: nx.MultiDiGraph) -> dict:
    """Resumen de |pendiente| en el grafo. Útil para comprobar que el MDT no mete ruido."""
    return _stats(np.array([d["grade"] for _, _, d in G.edges(data=True)], dtype=float))


def _grades_from(G: nx.MultiDiGraph, attr: str, max_grade: float) -> np.ndarray:
    """Pendientes (con signo, recortadas) calculadas desde el atributo de nodo ``attr``."""
    out = []
    for u, v, d in G.edges(data=True):
        length = d.get("length", 0.0)
        g = (G.nodes[v][attr] - G.nodes[u][attr]) / length if length and length > 0 else 0.0
        out.append(max(-max_grade, min(max_grade, g)))
    return np.array(out, dtype=float)


def smoothing_report(
    G: nx.MultiDiGraph,
    iterations: int = 1,
    max_distance: float | None = SMOOTH_MAX_DISTANCE,
    max_grade: float = MAX_GRADE,
    flip_threshold: float = 0.02,
) -> dict:
    """Compara las pendientes sin suavizar, con el suavizado local y con el antiguo (todos los
    vecinos), partiendo de ``elevation_raw``. No modifica ``G``.

    Devuelve ``{variante: estadísticas}``; cada variante (salvo "sin_suavizar") incluye
    ``frac_pendiente_invertida``: fracción de aristas con |pendiente sin suavizar| >
    ``flip_threshold`` cuyo signo pasa a ser el opuesto al suavizar (quedar en llano no cuenta).
    """
    if any("elevation_raw" not in d for _, d in G.nodes(data=True)):
        raise ValueError("Faltan 'elevation_raw': preparad el grafo con add_node_elevations.")
    raw = _grades_from(G, "elevation_raw", max_grade)
    report = {"sin_suavizar": _stats(raw)}
    for name, dist in (("suavizado_local", max_distance), ("suavizado_todos_los_vecinos", None)):
        H = G.copy()
        nx.set_node_attributes(H, {n: d["elevation_raw"] for n, d in H.nodes(data=True)}, "elevation")
        smooth_elevations(H, iterations, dist)
        g = _grades_from(H, "elevation", max_grade)
        mask = np.abs(raw) > flip_threshold
        flips = float(np.mean(g[mask] * raw[mask] < 0)) if mask.any() else 0.0
        stats = _stats(g)
        stats["frac_pendiente_invertida"] = flips
        report[name] = stats
    return report
