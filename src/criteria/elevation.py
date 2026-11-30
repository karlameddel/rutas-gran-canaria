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
MIN_VALID_ELEVATION = -100.0  # m. Fuera de [MIN, MAX] se considera valor inválido (nodata).
MAX_VALID_ELEVATION = 3000.0  # m. (el techo de Gran Canaria es ~1950 m)

_MINETTI_FLAT = 2.5          # J/(kg·m) en llano (término independiente del polinomio)
_MINETTI_RANGE = 0.45        # rango de validez del polinomio (pendiente de -45 % a +45 %)

# Bici (modelo propio simplificado, a calibrar y justificar):
_BIKE_UP = 35.0     # cada 1 % de subida suma 0,35 al factor (5 % -> x2,75)
_BIKE_DOWN = 15.0   # cada 1 % de bajada resta 0,15 al factor...
_BIKE_FLOOR = 0.4   # ...hasta un suelo (frenado, pedaleo parcial)


# --- Modelo de esfuerzo -------------------------------------------------------------------

def minetti_walk_cost(grade):
    """Coste energético de caminar, J/(kg·m), en función de la pendiente (fracción).

    Polinomio de Minetti et al. (2002), válido para pendientes entre -0,45 y 0,45.
    """
    i = np.clip(np.asarray(grade, dtype=float), -_MINETTI_RANGE, _MINETTI_RANGE)
    return 280.5 * i**5 - 58.7 * i**4 - 76.8 * i**3 + 51.9 * i**2 + 19.6 * i + _MINETTI_FLAT


def _walk_factor(g):
    return minetti_walk_cost(g) / _MINETTI_FLAT


def _bike_factor(g):
    g = np.asarray(g, dtype=float)
    return np.where(g >= 0, 1.0 + _BIKE_UP * g, np.maximum(_BIKE_FLOOR, 1.0 + _BIKE_DOWN * g))


_FACTORS = {"walk": _walk_factor, "bike": _bike_factor}


def effort_factor(grade, mode: str, max_grade: float = MAX_GRADE):
    """Factor de esfuerzo (1 = llano) para una pendiente o un array de pendientes.

    La pendiente se recorta a [-max_grade, max_grade] antes de evaluar el modelo.
    """
    if mode not in _FACTORS:
        raise ValueError(f"mode debe ser 'walk' o 'bike' (recibido: {mode!r})")
    g = np.clip(np.asarray(grade, dtype=float), -max_grade, max_grade)
    f = _FACTORS[mode](g)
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


def _bike_min_factor(max_grade: float) -> float:
    """Mínimo EXACTO del factor en bici: en subida el factor es >= 1; en bajada es
    max(suelo, 1 - _BIKE_DOWN * |pendiente|), que es mínimo en la bajada más fuerte."""
    return max(_BIKE_FLOOR, 1.0 - _BIKE_DOWN * max_grade)


_MIN_FACTORS = {"walk": _walk_min_factor, "bike": _bike_min_factor}


def min_effort_factor(mode: str, max_grade: float = MAX_GRADE, margin: float = 1.0 - 1e-12) -> float:
    """Cota inferior EXACTA de effort/length para el modo dado y ``max_grade``.

    Se calcula analíticamente (ver ``_walk_min_factor`` y ``_bike_min_factor``). El ``margin``
    solo absorbe el error de redondeo de coma flotante (1e-12 relativo).
    """
    if mode not in _MIN_FACTORS:
        raise ValueError(f"mode debe ser 'walk' o 'bike' (recibido: {mode!r})")
    return float(_MIN_FACTORS[mode](max_grade) * margin)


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


def smooth_elevations(G: nx.MultiDiGraph, iterations: int = 1) -> nx.MultiDiGraph:
    """Suaviza la elevación (media del nodo y sus vecinos) para reducir el ruido del MDT.

    El ruido se nota sobre todo en aristas cortas, donde un salto de pocos metros del MDT
    se convierte en una pendiente enorme.
    """
    for _ in range(iterations):
        new = {}
        for n in G.nodes:
            zs = [G.nodes[m]["elevation"] for m in set(nx.all_neighbors(G, n)) if m != n]
            z0 = G.nodes[n]["elevation"]
            new[n] = (z0 + sum(zs)) / (1 + len(zs)) if zs else z0
        nx.set_node_attributes(G, new, "elevation")
    return G


def add_node_elevations(G: nx.MultiDiGraph, dem_paths, smooth_iterations: int = 1):
    """Añade el atributo ``elevation`` (m) a cada nodo a partir del MDT."""
    nodes = list(G.nodes)
    xs = [G.nodes[n]["x"] for n in nodes]
    ys = [G.nodes[n]["y"] for n in nodes]
    elev = sample_dem(dem_paths, xs, ys)
    nx.set_node_attributes(G, {n: float(z) for n, z in zip(nodes, elev)}, "elevation")
    fill_missing_elevations(G)
    smooth_elevations(G, smooth_iterations)
    return G


# --- Pendiente y esfuerzo por arista ------------------------------------------------------

def add_edge_grades(G: nx.MultiDiGraph, max_grade: float = MAX_GRADE) -> nx.MultiDiGraph:
    """Añade ``grade`` (fracción, con signo) a cada arista dirigida u->v.

    Positiva si se sube al ir de u a v. Se recorta a [-max_grade, max_grade].
    """
    for u, v, data in G.edges(data=True):
        length = data.get("length", 0.0)
        if length and length > 0:
            g = (G.nodes[v]["elevation"] - G.nodes[u]["elevation"]) / length
        else:
            g = 0.0
        data["grade"] = max(-max_grade, min(max_grade, g))
    return G


def add_edge_effort(G: nx.MultiDiGraph, mode: str, max_grade: float = MAX_GRADE):
    """Añade ``effort`` = length * factor(grade) a cada arista (en metros equivalentes)."""
    edges = [d for _, _, d in G.edges(data=True)]
    lengths = np.array([d["length"] for d in edges], dtype=float)
    grades = np.array([d["grade"] for d in edges], dtype=float)
    effort = lengths * effort_factor(grades, mode, max_grade)
    for d, e in zip(edges, effort):
        d["effort"] = float(e)
    return G


def grade_stats(G: nx.MultiDiGraph) -> dict:
    """Resumen de |pendiente| en el grafo. Útil para comprobar que el MDT no mete ruido."""
    g = np.abs(np.array([d["grade"] for _, _, d in G.edges(data=True)], dtype=float))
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
