"""Mapas interactivos con folium: rutas, comparativa de criterios, isócronas y puntos.

Son las funciones de dibujo comunes del equipo. Todas devuelven un ``folium.Map`` que se
guarda con ``save_map`` y se abre en el navegador:

* ``routes_map``: varias rutas sobre el mismo mapa (una por algoritmo o por criterio), cada
  una en su capa, con su longitud, tiempo y esfuerzo al pasar el ratón.
* ``isochrone_map``: zona alcanzable desde un punto, por bandas (p. ej. 5, 10 y 15 min).
* ``points_map``: puntos coloreados por un valor numérico (p. ej. el índice de aislamiento).

Para añadir capas propias a uno de estos mapas, creadlo con ``layer_control=False``, añadid
las capas y terminad con ``add_layer_control(m)`` (ver su docstring).

Las rutas se dibujan con la geometría real de las calles (atributo ``geometry`` de OSMnx) y,
entre aristas paralelas, con la más barata según ``weight``, igual que hacen los algoritmos.
"""
from __future__ import annotations

import html
from bisect import bisect_left
from math import inf
from pathlib import Path

import folium
from branca.colormap import LinearColormap, StepColormap

GRAN_CANARIA_CENTER = (27.96, -15.60)
# Mapas de fondo (se cambian en el control de capas). Ninguno necesita clave de API y todos
# funcionan abriendo el HTML con doble clic. No usamos los de CARTO ("CartoDB positron"), que
# ahora piden clave, ni los de openstreetmap.org, que bloquean (403) las páginas abiertas
# desde el disco porque el navegador no envía la cabecera Referer.
TILES = {
    "Gris claro": "Esri.WorldGrayCanvas",
    "Relieve": "OpenTopoMap",
    "Calles": "Esri.WorldStreetMap",
    "Satélite": "Esri.WorldImagery",
}

# Las rutas y las calles dibujadas salen de OpenStreetMap: la licencia (ODbL) pide citarlo
# aunque el mapa de fondo sea de otro proveedor.
OSM_ATTRIBUTION = "Red viaria: © OpenStreetMap contributors (ODbL)"

# Colores bien distinguibles entre sí (y para daltonismo rojo-verde)
PALETTE = ["#1f77b4", "#d62728", "#2ca02c", "#ff7f0e", "#9467bd", "#8c564b", "#e377c2"]
# Escala viridis (legible en blanco y negro y para daltonismo). Bandas de isócronas: de la
# más cercana (morado) a la más lejana (amarillo)
VIRIDIS = ["#440154", "#3b528b", "#21918c", "#5ec962", "#fde725"]
BAND_COLORS = VIRIDIS

# Nota obligatoria (art. 6.b de la licencia) en todo lo que derive del MDT: pendiente,
# esfuerzo, aislamiento... Se pasa como ``attribution=COPERNICUS_ATTRIBUTION``.
COPERNICUS_ATTRIBUTION = (
    "produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and "
    "Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; "
    "all rights reserved"
)


# --- Geometría de las rutas -----------------------------------------------------------------

def _node_latlon(G, n) -> tuple[float, float]:
    return G.nodes[n]["y"], G.nodes[n]["x"]


def _edge_data(G, u, v, weight="length") -> dict:
    """Atributos de la arista u -> v; entre paralelas, la más barata según ``weight``."""
    return min(G[u][v].values(), key=lambda d: d.get(weight, d.get("length", inf)))


def _edge_latlon(G, u, v, data) -> list[tuple[float, float]]:
    """Puntos (lat, lon) de la arista, de u a v. Sin ``geometry``, la recta entre los nodos."""
    start, end = _node_latlon(G, u), _node_latlon(G, v)
    geom = data.get("geometry")
    if geom is None:
        return [start, end]
    pts = [(lat, lon) for lon, lat, *_ in geom.coords]

    def d2(a, b):
        return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2

    # Por si la geometría viene guardada en sentido contrario al de la arista
    if d2(pts[0], start) > d2(pts[-1], start):
        pts.reverse()
    return pts


def route_coords(G, path, weight="length") -> list[tuple[float, float]]:
    """Lista de (lat, lon) que sigue las calles del camino ``path`` (lista de nodos)."""
    if not path:
        return []
    if len(path) == 1:
        return [_node_latlon(G, path[0])]
    coords = []
    for u, v in zip(path, path[1:]):
        pts = _edge_latlon(G, u, v, _edge_data(G, u, v, weight))
        coords.extend(pts if not coords else pts[1:])
    return coords


def path_totals(G, path, weight="length", attrs=("length", "travel_time", "effort")) -> dict:
    """Suma de ``attrs`` a lo largo del camino (los que tengan todas sus aristas)."""
    totals = {}
    edges = [_edge_data(G, u, v, weight) for u, v in zip(path, path[1:])]
    for a in attrs:
        if all(a in d for d in edges):
            totals[a] = float(sum(d[a] for d in edges))
    return totals


def describe_totals(totals: dict) -> str:
    """Texto corto, p. ej. "12,3 km · 15 min · esfuerzo 14,1 km"."""
    parts = []
    if "length" in totals:
        parts.append(f"{totals['length'] / 1000:.1f} km")
    if "travel_time" in totals:
        parts.append(f"{totals['travel_time'] / 60:.0f} min")
    if "effort" in totals:
        parts.append(f"esfuerzo {totals['effort'] / 1000:.1f} km")
    return " · ".join(parts).replace(".", ",")


# --- Mapas base y utilidades ----------------------------------------------------------------

def base_map(
    center=GRAN_CANARIA_CENTER,
    zoom: int = 10,
    tiles=None,
    title: str | None = None,
    attribution: str | None = None,
):
    """Mapa vacío centrado en Gran Canaria, con un título opcional arriba a la izquierda.

    ``tiles``: {nombre: proveedor de xyzservices} con los mapas de fondo (el primero es el
    que se ve al abrir); por defecto, ``TILES``. ``attribution``: texto que se añade a los
    créditos de abajo a la derecha (p. ej. ``COPERNICUS_ATTRIBUTION``), además de
    ``OSM_ATTRIBUTION``, que va siempre.
    """
    import xyzservices.providers as xyz

    m = folium.Map(location=center, zoom_start=zoom, tiles=None, control_scale=True)
    for i, (name, provider) in enumerate((tiles or TILES).items()):
        tp = xyz.query_name(provider)
        attr = f"{tp.html_attribution} | {html.escape(OSM_ATTRIBUTION)}"
        if attribution:
            attr += f" | {html.escape(attribution)}"
        folium.TileLayer(tp, name=name, attr=attr, show=(i == 0)).add_to(m)
    if title:
        m.get_root().header.add_child(folium.Element(_TITLE_CSS))
        m.get_root().html.add_child(folium.Element(
            f'<div class="map-title"><b>{html.escape(title)}</b></div>'
        ))
    return m


# Arriba a la izquierda, al lado del zoom. Con la ventana estrecha bajaría a la altura de la
# leyenda de colores (arriba a la derecha, ~330 px) y se montarían: entonces va debajo de ella.
_TITLE_CSS = """<style>
.map-title {
    position: fixed; top: 10px; left: 50px; max-width: 45%; z-index: 1000;
    background: white; padding: 6px 10px; border-radius: 4px;
    box-shadow: 0 1px 4px rgba(0,0,0,.3); font: 14px sans-serif;
}
@media (max-width: 800px) {
    .map-title { top: 75px; left: 10px; max-width: calc(100% - 20px); font-size: 13px; }
}
</style>"""


def add_layer_control(m):
    """Añade el control de capas (abierto, abajo a la derecha: hace de leyenda).

    Tiene que ser lo ÚLTIMO que se añade al mapa: folium escribe el control en el HTML en el
    orden en que se añadió y solo conoce las capas que ya estaban. Por eso ``routes_map``,
    ``isochrone_map`` y ``points_map`` tienen ``layer_control=False``: para añadir capas
    propias a su mapa y llamar a esta función al final.
    """
    folium.LayerControl(position="bottomright", collapsed=False).add_to(m)
    return m


def _legend_label(color: str, text: str) -> str:
    """Nombre de capa con un cuadradito del color: el control de capas hace de leyenda."""
    return f'<span style="color:{color}">&#9632;</span> {html.escape(text)}'


def add_endpoints(m, G, source, target, source_label="Origen", target_label="Destino"):
    """Marcadores de origen (verde) y destino (rojo)."""
    folium.Marker(_node_latlon(G, source), tooltip=source_label,
                  icon=folium.Icon(color="green", icon="play")).add_to(m)
    folium.Marker(_node_latlon(G, target), tooltip=target_label,
                  icon=folium.Icon(color="red", icon="flag")).add_to(m)
    return m


def save_map(m, path) -> Path:
    """Guarda el mapa como HTML (crea la carpeta si hace falta) y devuelve la ruta."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    m.save(str(path))
    return path


# --- 1. Rutas -------------------------------------------------------------------------------

def _as_path(route) -> list:
    """Acepta una lista de nodos o un ``RouteResult``."""
    return list(getattr(route, "path", route) or [])


def routes_map(
    G,
    routes: dict,
    weight="length",
    title: str | None = None,
    info: dict | None = None,
    colors: list | None = None,
    tiles=None,
    graphs: dict | None = None,
    attribution: str | None = None,
    layer_control: bool = True,
):
    """Dibuja varias rutas sobre el mismo mapa.

    ``routes``: {etiqueta: camino o RouteResult}, p. ej. {"Dijkstra": r1, "A*": r2} o
    {"Más corta": p1, "Más rápida": p2}. ``weight`` (texto o {etiqueta: peso}) decide qué
    arista paralela se dibuja. ``info``: {etiqueta: texto extra para el tooltip}, p. ej.
    nodos expandidos y tiempo de cálculo. ``graphs``: {etiqueta: grafo} para rutas que
    vienen de otra red (p. ej. comparar coche, bici y a pie); las demás usan ``G``.

    Cada ruta va en su capa (se puede ocultar). La primera se dibuja más ancha y las
    siguientes más estrechas y encima, así se ven todas aunque coincidan.
    """
    routes = {k: _as_path(r) for k, r in routes.items()}
    found = {k: p for k, p in routes.items() if p}
    if not found:
        raise ValueError("Ninguna ruta tiene camino.")
    colors = colors or PALETTE
    info = info or {}
    m = base_map(title=title, tiles=tiles, attribution=attribution)

    all_coords = []
    n = len(found)
    for i, (label, path) in enumerate(found.items()):
        w = weight.get(label, "length") if isinstance(weight, dict) else weight
        Gi = (graphs or {}).get(label, G)
        color = colors[i % len(colors)]
        coords = route_coords(Gi, path, w)
        all_coords.extend(coords)
        text = describe_totals(path_totals(Gi, path, w))
        if label in info:
            text += f" · {info[label]}"
        group = folium.FeatureGroup(name=_legend_label(color, f"{label}: {text}"))
        folium.PolyLine(
            coords,
            color=color,
            weight=4 + 3 * (n - 1 - i),   # la primera, la más ancha
            opacity=0.85,
            tooltip=f"<b>{html.escape(label)}</b><br>{html.escape(text)}",
        ).add_to(group)
        group.add_to(m)

    label, first = next(iter(found.items()))
    add_endpoints(m, (graphs or {}).get(label, G), first[0], first[-1])
    for label, path in routes.items():
        if not path:
            print(f"Aviso: '{label}' no tiene camino y no se dibuja.")
    if layer_control:
        add_layer_control(m)
    _fit(m, all_coords, n)
    return m


def _bounds(coords):
    lats = [c[0] for c in coords]
    lons = [c[1] for c in coords]
    return [(min(lats), min(lons)), (max(lats), max(lons))]


def _fit(m, coords, n_layers: int):
    """Encuadra ``coords`` dejando sitio arriba para el título y abajo para la leyenda."""
    if not coords:
        return
    legend = 22 * (len(TILES) + n_layers) + 30   # alto aproximado del control de capas (px)
    m.fit_bounds(_bounds(coords), padding_top_left=(20, 60), padding_bottom_right=(20, legend))


# --- 2. Isócronas ---------------------------------------------------------------------------

def isochrone_lines(G, reach: dict, radii, weight="travel_time") -> list[list]:
    """Reparte las calles alcanzables en bandas: una lista de líneas (lat, lon) por radio.

    Una calle u - v va a la primera banda cuyo radio alcanza para recorrerla ENTERA:
    min(coste(u) + w(u, v), coste(v) + w(v, u)), contando solo los sentidos que existen. Es
    al menos el coste de sus dos extremos, así que una calle larga entre dos nodos cercanos
    no aparece antes de tiempo. Las que no se recorren enteras con el radio mayor no se
    dibujan. Las calles de doble sentido salen una sola vez.
    """
    radii = sorted(radii)
    lines = [[] for _ in radii]
    seen = set()
    for u in reach:
        for v in G.successors(u):
            if v not in reach or u == v or frozenset((u, v)) in seen:
                continue
            seen.add(frozenset((u, v)))
            data = _edge_data(G, u, v, weight)
            cost = reach[u] + data[weight]
            if G.has_edge(v, u):
                cost = min(cost, reach[v] + _edge_data(G, v, u, weight)[weight])
            i = bisect_left(radii, cost)
            if i < len(radii):
                lines[i].append(_edge_latlon(G, u, v, data))
    return lines


def isochrone_map(
    G,
    source,
    radii,
    weight="travel_time",
    reach: dict | None = None,
    unit: str | None = None,
    scale: float | None = None,
    title: str | None = None,
    colors: list | None = None,
    tiles=None,
    attribution: str | None = None,
    layer_control: bool = True,
):
    """Calles alcanzables desde ``source``, coloreadas por bandas de coste.

    ``radii`` en las unidades de ``weight`` (segundos con ``travel_time``, metros con
    ``length``). Para las etiquetas se dividen entre ``scale`` y se les añade ``unit``; por
    defecto, minutos con ``travel_time`` y metros con lo demás. ``reach`` ({nodo: coste})
    permite pasar una búsqueda ya hecha; si no, se calcula con ``dijkstra_reach``.

    Cada calle va a la banda del coste de recorrerla entera (ver ``isochrone_lines``).
    """
    radii = sorted(radii)
    if not radii:
        raise ValueError("Hace falta al menos un radio.")
    if reach is None:
        from src.algorithms.isochrones import dijkstra_reach

        reach = dijkstra_reach(G, source, radii[-1], weight)
    if unit is None:
        unit = "min" if weight == "travel_time" else "m"
    if scale is None:
        scale = 60.0 if weight == "travel_time" else 1.0
    colors = colors or BAND_COLORS
    if len(radii) > len(colors):
        raise ValueError(f"Como mucho {len(colors)} bandas con estos colores.")

    lines = isochrone_lines(G, reach, radii, weight)

    m = base_map(center=_node_latlon(G, source), zoom=13, title=title, tiles=tiles,
                 attribution=attribution)
    labels = []
    prev = 0.0
    for i, r in enumerate(radii):
        lo, hi = prev / scale, r / scale
        labels.append(f"{lo:g}–{hi:g} {unit}".replace(".", ","))
        prev = r
    # De la banda más lejana a la más cercana, para que las cercanas queden encima
    for i in reversed(range(len(radii))):
        if not lines[i]:
            continue
        group = folium.FeatureGroup(name=_legend_label(colors[i], labels[i]))
        folium.PolyLine(lines[i], color=colors[i], weight=3, opacity=0.9,
                        tooltip=labels[i]).add_to(group)
        group.add_to(m)

    folium.Marker(_node_latlon(G, source), tooltip="Origen",
                  icon=folium.Icon(color="green", icon="play")).add_to(m)
    StepColormap(
        colors[: len(radii)],
        index=[0.0] + [r / scale for r in radii],
        vmin=0.0,
        vmax=radii[-1] / scale,
        caption=f"Coste desde el origen ({unit})",
    ).add_to(m)
    if layer_control:
        add_layer_control(m)
    coords = [p for band_lines in lines for line in band_lines for p in line]
    _fit(m, coords, sum(1 for band_lines in lines if band_lines))
    return m


# --- 3. Puntos coloreados por un valor ------------------------------------------------------

def points_map(
    df,
    value: str,
    lat: str = "y",
    lon: str = "x",
    valid: str | None = "valid",
    caption: str | None = None,
    title: str | None = None,
    vmin: float | None = None,
    vmax: float | None = None,
    colors=tuple(VIRIDIS),
    radius: float = 4,
    tooltip_cols=(),
    tiles=None,
    attribution: str | None = None,
    layer_control: bool = True,
):
    """Un círculo por fila de ``df``, coloreado por la columna ``value`` (escala viridis).

    Pensada para el índice de aislamiento de ``analysis.isolation_index`` (columnas ``x``,
    ``y``, ``isolation`` y ``valid``), pero vale para cualquier tabla con coordenadas. Las
    filas con ``valid`` falso se dibujan en gris y en su propia capa.
    """
    import pandas as pd

    ok = df[df[valid].astype(bool)] if valid and valid in df else df
    bad = df[~df[valid].astype(bool)] if valid and valid in df else df.iloc[:0]
    if ok.empty:
        raise ValueError("No hay ninguna fila válida que dibujar.")
    vmin = float(ok[value].min()) if vmin is None else vmin
    vmax = float(ok[value].max()) if vmax is None else vmax
    if vmax <= vmin:
        vmax = vmin + 1e-9
    cmap = LinearColormap(list(colors), vmin=vmin, vmax=vmax, caption=caption or value)

    m = base_map(title=title, tiles=tiles, attribution=attribution)

    def tip(row):
        lines = [f"{value}: {row[value]:.3f}"]
        for c in tooltip_cols:
            v = row[c]
            lines.append(f"{c}: {v:.3f}" if isinstance(v, float) else f"{c}: {v}")
        return "<br>".join(html.escape(s) for s in lines)

    if not bad.empty:
        g_bad = folium.FeatureGroup(name=_legend_label("#999999", f"No válidos ({len(bad)})"))
        for _, row in bad.iterrows():
            folium.CircleMarker((row[lat], row[lon]), radius=radius * 0.7, color="#999999",
                                weight=1, fill=True, fill_opacity=0.5).add_to(g_bad)
        g_bad.add_to(m)

    g_ok = folium.FeatureGroup(name=f"{html.escape(caption or value)} ({len(ok)})")
    for _, row in ok.iterrows():
        c = cmap(float(row[value])) if pd.notna(row[value]) else "#999999"
        folium.CircleMarker((row[lat], row[lon]), radius=radius, color=c, weight=0,
                            fill=True, fill_color=c, fill_opacity=0.85,
                            tooltip=tip(row)).add_to(g_ok)
    g_ok.add_to(m)

    cmap.add_to(m)
    if layer_control:
        add_layer_control(m)
    _fit(m, list(zip(df[lat], df[lon])), 2 if not bad.empty else 1)
    return m
