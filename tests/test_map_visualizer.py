"""Tests de los mapas de folium (sin red: solo se genera el HTML, no se descargan teselas)."""
import json

import networkx as nx
import pandas as pd
import pytest

# Si falta folium o shapely, se saltan estos tests en vez de fallar (como los de rasterio).
# Tiene que ir antes de importar map_visualizer, que importa folium al cargarse.
folium = pytest.importorskip("folium")
LineString = pytest.importorskip("shapely.geometry").LineString

from src.algorithms.common import RouteResult  # noqa: E402
from src.algorithms.dijkstra import dijkstra  # noqa: E402
from src.algorithms.isochrones import dijkstra_reach  # noqa: E402
from src.visualization import map_visualizer as mv  # noqa: E402


def has(page: str, text: str) -> bool:
    """¿Aparece ``text`` en el HTML? folium escribe los nombres de capa como JSON, con las tildes escapadas."""
    return text in page or json.dumps(text)[1:-1] in page


@pytest.fixture
def city():
    """Cuatro nodos en línea (oeste -> este), a ~100 m entre sí.

    - 1 -> 2 tiene una curva (geometry con un punto intermedio).
    - 2 -> 3 tiene dos aristas paralelas: corta (100 m, lenta) y larga (300 m, rápida), con
      geometrías distintas para saber cuál se dibuja.
    - 3 -> 4 guarda su geometry al revés (de 4 a 3).
    - Todas tienen también el sentido contrario, salvo 3 -> 4 (sentido único).
    """
    G = nx.MultiDiGraph()
    xs = {1: -15.4200, 2: -15.4190, 3: -15.4180, 4: -15.4170}
    for n, x in xs.items():
        G.add_node(n, x=x, y=28.10)

    def add(u, v, length, tt, geom=None):
        d = {"length": length, "travel_time": tt}
        if geom is not None:
            d["geometry"] = LineString(geom)
        G.add_edge(u, v, **d)

    bend = [(xs[1], 28.10), (-15.4195, 28.1005), (xs[2], 28.10)]
    add(1, 2, 120.0, 10.0, bend)
    add(2, 1, 120.0, 10.0, bend[::-1])
    add(2, 3, 100.0, 30.0, [(xs[2], 28.10), (-15.4185, 28.1001), (xs[3], 28.10)])  # corta
    add(2, 3, 300.0, 15.0, [(xs[2], 28.10), (-15.4185, 28.0990), (xs[3], 28.10)])  # rápida
    add(3, 2, 100.0, 30.0)
    add(3, 4, 100.0, 10.0, [(xs[4], 28.10), (xs[3], 28.10)])   # geometry al revés
    return G


# --- Geometría ------------------------------------------------------------------------------

def test_route_coords_follows_geometry_and_starts_at_source(city):
    coords = mv.route_coords(city, [1, 2], "length")
    assert coords == [(28.10, -15.4200), (28.1005, -15.4195), (28.10, -15.4190)]


def test_route_coords_uses_cheapest_parallel_edge(city):
    # Por distancia se dibuja la corta (punto intermedio al norte, 28.1001); por tiempo, la
    # rápida (al sur, 28.0990): la misma arista que eligen los algoritmos.
    by_length = mv.route_coords(city, [2, 3], "length")
    by_time = mv.route_coords(city, [2, 3], "travel_time")
    assert by_length[1] == (28.1001, -15.4185)
    assert by_time[1] == (28.0990, -15.4185)


def test_route_coords_fixes_reversed_geometry(city):
    assert mv.route_coords(city, [3, 4]) == [(28.10, -15.4180), (28.10, -15.4170)]


def test_route_coords_without_geometry_uses_straight_line(city):
    assert mv.route_coords(city, [3, 2]) == [(28.10, -15.4180), (28.10, -15.4190)]


def test_route_coords_joins_edges_without_repeating_points(city):
    coords = mv.route_coords(city, [1, 2, 3, 4], "length")
    assert len(coords) == 3 + 2 + 1          # 3 de la curva, +2 de 2->3, +1 de 3->4
    assert coords[0] == (28.10, -15.4200) and coords[-1] == (28.10, -15.4170)
    assert len(set(coords)) == len(coords)


def test_route_coords_trivial_paths(city):
    assert mv.route_coords(city, []) == []
    assert mv.route_coords(city, [2]) == [(28.10, -15.4190)]


def test_path_totals_match_the_cost_of_the_algorithm(city):
    for weight in ("length", "travel_time"):
        r = dijkstra(city, 1, 4, weight)
        assert mv.path_totals(city, r.path, weight)[weight] == pytest.approx(r.cost)
    # Por tiempo se va por la paralela rápida: 300 m y 15 s en 2 -> 3
    assert mv.path_totals(city, [1, 2, 3, 4], "travel_time") == {"length": 520.0, "travel_time": 35.0}


def test_describe_totals():
    assert mv.describe_totals({"length": 12345.0, "travel_time": 905.0}) == "12,3 km · 15 min"
    assert mv.describe_totals({"length": 1000.0, "effort": 1500.0}) == "1,0 km · esfuerzo 1,5 km"


# --- Mapas ----------------------------------------------------------------------------------

def test_routes_map_draws_each_route_with_its_info(city):
    routes = {
        "Más corta": dijkstra(city, 1, 4, "length"),
        "Más rápida": dijkstra(city, 1, 4, "travel_time").path,   # vale también una lista
    }
    m = mv.routes_map(city, routes, weight={"Más corta": "length", "Más rápida": "travel_time"},
                      title="Prueba", info={"Más corta": "123 nodos expandidos"})
    assert isinstance(m, folium.Map)
    page = m.get_root().render()
    assert has(page, "Más corta: 0,3 km") and has(page, "123 nodos expandidos")
    assert has(page, "Más rápida: 0,5 km")
    assert has(page, "Prueba")
    assert page.count("L.polyline(") == 2


def test_routes_map_skips_routes_without_path(city):
    routes = {"Con camino": [1, 2], "Sin camino": RouteResult([], float("inf"), 0)}
    page = mv.routes_map(city, routes).get_root().render()
    assert page.count("L.polyline(") == 1
    with pytest.raises(ValueError):
        mv.routes_map(city, {"Sin camino": []})


def test_routes_map_with_routes_from_other_graphs(city):
    other = nx.MultiDiGraph()
    other.add_node("a", x=-15.0, y=28.0)
    other.add_node("b", x=-15.1, y=28.1)
    other.add_edge("a", "b", length=260.0)
    m = mv.routes_map(city, {"Ciudad": [1, 2], "Otra red": ["a", "b"]},
                      graphs={"Otra red": other})
    assert has(m.get_root().render(), "Otra red: 0,3 km")


def test_attribution_is_added_to_the_credits(city):
    page = mv.routes_map(city, {"r": [1, 2]}, attribution=mv.COPERNICUS_ATTRIBUTION).get_root().render()
    assert has(page, "Copernicus WorldDEM-30")
    plain = mv.routes_map(city, {"r": [1, 2]}).get_root().render()
    assert "Copernicus" not in plain
    assert has(plain, "OpenStreetMap contributors")      # la red siempre se cita
    assert "tile.openstreetmap.org" not in plain        # bloquea los HTML abiertos con doble clic


def test_isochrone_lines_put_each_street_in_the_right_band(city):
    reach = dijkstra_reach(city, 1, 100.0, "travel_time")
    lines = mv.isochrone_lines(city, reach, [10.0, 30.0], "travel_time")
    # 1-2 (10 s) en la primera banda; 2-3 (rápida, llega a los 25 s) en la segunda;
    # 3-4 se recorre entera a los 35 s, fuera del radio mayor: no se dibuja.
    assert len(lines[0]) == 1 and len(lines[1]) == 1
    assert lines[1][0][1] == (28.0990, -15.4185)


def test_isochrone_lines_skip_long_streets_between_close_nodes():
    """Dos nodos alcanzables en 5 s unidos por una calle de 50 s: la calle no está a 10 s."""
    G = nx.MultiDiGraph()
    for n, x in enumerate([0.0, 0.001, 0.002]):
        G.add_node(n, x=x, y=0.0)
    G.add_edge(0, 1, travel_time=5.0)
    G.add_edge(0, 2, travel_time=5.0)
    G.add_edge(1, 2, travel_time=50.0)
    G.add_edge(2, 1, travel_time=50.0)
    reach = dijkstra_reach(G, 0, 10.0, "travel_time")
    assert set(reach) == {0, 1, 2}
    lines = mv.isochrone_lines(G, reach, [10.0], "travel_time")
    assert len(lines[0]) == 2   # 0-1 y 0-2, pero no 1-2


def test_isochrone_map_builds_one_layer_per_band(city):
    m = mv.isochrone_map(city, 1, [10.0, 30.0], "travel_time", unit="s", scale=1.0)
    page = m.get_root().render()
    assert has(page, "0–10 s") and has(page, "10–30 s")
    assert page.count("L.polyline(") == 2
    assert has(page, "Origen")
    with pytest.raises(ValueError):
        mv.isochrone_map(city, 1, [], "travel_time")


def test_points_map_greys_out_invalid_rows():
    df = pd.DataFrame({
        "x": [-15.40, -15.50, -15.60],
        "y": [28.10, 28.00, 27.90],
        "isolation": [0.1, 0.5, 0.9],
        "valid": [True, True, False],
    })
    m = mv.points_map(df, "isolation", caption="Aislamiento", tooltip_cols=("valid",))
    page = m.get_root().render()
    assert page.count("L.circleMarker(") == 3
    assert has(page, "No válidos (1)") and has(page, "Aislamiento (2)")
    with pytest.raises(ValueError):
        mv.points_map(df.assign(valid=False), "isolation")


def test_save_map_creates_the_folder(city, tmp_path):
    path = mv.save_map(mv.routes_map(city, {"r": [1, 2]}), tmp_path / "sub" / "mapa.html")
    assert path.exists() and "leaflet" in path.read_text(encoding="utf-8").lower()



# --- Control de capas y título ----------------------------------------------------------------

def _points_df():
    return pd.DataFrame({"x": [-15.40, -15.50], "y": [28.10, 28.00],
                         "isolation": [0.1, 0.5], "valid": [True, True]})


def test_each_map_has_exactly_one_layer_control_by_default(city):
    maps = [
        mv.routes_map(city, {"r": [1, 2]}),
        mv.isochrone_map(city, 1, [10.0, 30.0], "travel_time"),
        mv.points_map(_points_df(), "isolation"),
    ]
    for m in maps:
        assert m.get_root().render().count("L.control.layers(") == 1


def test_layer_control_can_be_added_after_extra_layers():
    """Con layer_control=False se añaden capas propias y el control va al final: así
    conoce todas las capas (si se escribe antes, el navegador no lo muestra)."""
    m = mv.points_map(_points_df(), "isolation", layer_control=False)
    assert "L.control.layers(" not in m.get_root().render()
    extra = folium.FeatureGroup(name="Capa extra").add_to(m)
    mv.add_layer_control(m)
    page = m.get_root().render()
    assert page.count("L.control.layers(") == 1
    control = page.find("var layer_control_")      # empieza el control: la lista de capas
    assert control != -1
    groups = [c.get_name() for c in m._children.values() if isinstance(c, folium.FeatureGroup)]
    assert extra.get_name() in groups and len(groups) == 2
    for name in groups:
        assert page.find(f"var {name}") < control, name
    assert has(page[control:], "Capa extra")


def test_title_moves_below_the_colour_legend_on_narrow_windows(city):
    page = mv.routes_map(city, {"r": [1, 2]}, title="Prueba").get_root().render()
    assert 'class="map-title"' in page and "@media (max-width: 800px)" in page
    assert "map-title" not in mv.routes_map(city, {"r": [1, 2]}).get_root().render()