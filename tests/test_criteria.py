"""Tests de elevación, esfuerzo, preferencia de vías, pesos y análisis (con grafos sintéticos).

Ejecutar desde la raíz del repo:  python -m pytest tests/test_criteria.py
"""
import math

import networkx as nx
import numpy as np
import pandas as pd
import pytest

from src.criteria import elevation as elev
from src.criteria import road_preference as pref
from src.data import weights
from src.experiments import analysis


# --- Utilidades ---------------------------------------------------------------------------

def make_graph(nodes: dict, edges: list) -> nx.MultiDiGraph:
    """nodes: {id: (x, y, elevación)}; edges: [(u, v, longitud)] (se añaden en ambos sentidos)."""
    G = nx.MultiDiGraph()
    for n, (x, y, z) in nodes.items():
        G.add_node(n, x=x, y=y, elevation=z)
    for u, v, length in edges:
        G.add_edge(u, v, length=float(length), highway="residential")
        G.add_edge(v, u, length=float(length), highway="residential")
    return G


def make_grid(width: int, height: int, slope: float) -> nx.MultiDiGraph:
    """Rejilla de nodos separados 100 m; la elevación sube ``slope`` (fracción) a lo largo de x."""
    nodes = {(i, j): (-15.5 + i * 1e-3, 28.0 + j * 1e-3, i * 100.0 * slope)
             for i in range(width) for j in range(height)}
    edges = []
    for i in range(width):
        for j in range(height):
            if i + 1 < width:
                edges.append(((i, j), (i + 1, j), 100.0))
            if j + 1 < height:
                edges.append(((i, j), (i, j + 1), 100.0))
    return make_graph(nodes, edges)


def prepare(G, mode="walk"):
    elev.add_edge_grades(G)
    elev.add_edge_effort(G, mode)
    pref.add_road_preference(G, mode)
    weights.add_combined_weights(G)
    return G


# --- Modelo de esfuerzo -------------------------------------------------------------------

@pytest.mark.parametrize("mode", ["walk", "bike"])
def test_flat_factor_is_one(mode):
    assert elev.effort_factor(0.0, mode) == pytest.approx(1.0)


@pytest.mark.parametrize("mode", ["walk", "bike"])
@pytest.mark.parametrize("grade", [0.02, 0.05, 0.10, 0.20])
def test_uphill_costs_more_than_flat(mode, grade):
    assert elev.effort_factor(grade, mode) > 1.0


def test_uphill_cost_increases_with_grade():
    for mode in ("walk", "bike"):
        values = [elev.effort_factor(g, mode) for g in (0.0, 0.05, 0.10, 0.20, 0.30)]
        assert values == sorted(values)


def test_gentle_downhill_is_cheaper():
    assert elev.effort_factor(-0.08, "walk") < 1.0
    assert elev.effort_factor(-0.05, "bike") < 1.0


@pytest.mark.parametrize("mode", ["walk", "bike"])
def test_min_factor_is_a_valid_lower_bound(mode):
    grid = np.linspace(-elev.MAX_GRADE, elev.MAX_GRADE, 5001)
    factors = elev.effort_factor(grid, mode)
    fmin = elev.EFFORT_MIN_FACTOR[mode]
    assert 0 < fmin < 1
    assert np.all(factors >= fmin)


@pytest.mark.parametrize("mode", ["walk", "bike"])
@pytest.mark.parametrize("max_grade", [0.03, 0.05, 0.15, 0.30, 0.45])
def test_exact_min_factor_matches_a_dense_grid(mode, max_grade):
    grid = np.linspace(-max_grade, max_grade, 200001)
    brute = float(np.min(elev.effort_factor(grid, mode, max_grade)))
    exact = elev.min_effort_factor(mode, max_grade, margin=1.0)
    assert exact <= brute + 1e-12            # nunca por encima del mínimo real
    assert exact == pytest.approx(brute, abs=1e-6)   # y prácticamente igual


def test_walk_minimum_is_inside_the_range_for_the_default_grade():
    # El mínimo del polinomio a pie está en una bajada moderada (~ -15 %), no en un extremo.
    assert elev.EFFORT_MIN_FACTOR["walk"] == pytest.approx(0.374, abs=0.002)
    assert elev.EFFORT_MIN_FACTOR["bike"] == pytest.approx(0.4, abs=1e-6)


def test_grade_is_clipped_before_evaluating_the_model():
    assert elev.effort_factor(0.9, "walk") == pytest.approx(elev.effort_factor(elev.MAX_GRADE, "walk"))
    assert elev.effort_factor(-0.9, "bike") == pytest.approx(elev.effort_factor(-elev.MAX_GRADE, "bike"))


def test_invalid_mode_raises():
    with pytest.raises(ValueError):
        elev.effort_factor(0.1, "drive")


# --- Lectura del MDT ----------------------------------------------------------------------

def test_sample_dem_combines_tiles(monkeypatch):
    def fake(path, xs, ys):
        xs = np.asarray(xs)
        if path == "A":
            return np.where(xs < 0, 100.0, np.nan)
        return np.where(xs >= 0, 200.0, np.nan)

    monkeypatch.setattr(elev, "_sample_one", fake)
    z = elev.sample_dem(["A", "B"], [-1.0, 1.0, 5.0], [0.0, 0.0, 0.0])
    assert list(z) == [100.0, 200.0, 200.0]


def test_sample_dem_discards_invalid_values(monkeypatch):
    monkeypatch.setattr(elev, "_sample_one",
                        lambda p, xs, ys: np.array([-9999.0, 500.0, 5000.0]))
    z = elev.sample_dem("x.tif", [0, 0, 0], [0, 0, 0])
    assert np.isnan(z[0]) and z[1] == 500.0 and np.isnan(z[2])


def test_sample_dem_real_geotiff(tmp_path):
    """Necesita rasterio; se salta si no está instalado."""
    rasterio = pytest.importorskip("rasterio")
    from rasterio.transform import from_origin

    data = np.tile(np.arange(10, dtype="float32") * 10.0, (10, 1))  # elevación = 10 * columna
    path = tmp_path / "dem.tif"
    with rasterio.open(path, "w", driver="GTiff", height=10, width=10, count=1,
                       dtype="float32", crs="EPSG:4326",
                       transform=from_origin(-16.0, 28.0, 0.01, 0.01), nodata=-9999.0) as dst:
        dst.write(data, 1)
    z = elev.sample_dem(path, [-15.995, -15.955, -15.0], [27.995, 27.995, 27.995])
    assert z[0] == pytest.approx(0.0)
    assert z[1] == pytest.approx(40.0)
    assert np.isnan(z[2])  # fuera del raster


# --- Elevación de nodos y pendiente -------------------------------------------------------

def test_fill_missing_elevations():
    G = make_graph({0: (0, 0, 0.0), 1: (0, 0, float("nan")), 2: (0, 0, float("nan")), 3: (0, 0, 30.0)},
                   [(0, 1, 50), (1, 2, 50), (2, 3, 50)])
    elev.fill_missing_elevations(G)
    values = [G.nodes[n]["elevation"] for n in G.nodes]
    assert all(math.isfinite(z) for z in values)
    assert all(0.0 <= z <= 30.0 for z in values)


def test_fill_missing_raises_when_nothing_to_propagate():
    G = make_graph({0: (0, 0, float("nan")), 1: (0, 0, float("nan"))}, [(0, 1, 50)])
    with pytest.raises(ValueError):
        elev.fill_missing_elevations(G)


def test_smoothing_reduces_spikes():
    G = make_graph({0: (0, 0, 0.0), 1: (0, 0, 10.0), 2: (0, 0, 0.0)}, [(0, 1, 20), (1, 2, 20)])
    elev.smooth_elevations(G, 1)
    assert G.nodes[1]["elevation"] == pytest.approx(10.0 / 3)
    assert G.nodes[0]["elevation"] == pytest.approx(5.0)


def test_smoothing_ignores_far_neighbours():
    # Vecinos a 50 m (> 30 m por defecto): no se promedia nada.
    G = make_graph({0: (0, 0, 0.0), 1: (0, 0, 10.0), 2: (0, 0, 0.0)}, [(0, 1, 50), (1, 2, 50)])
    elev.smooth_elevations(G, 1)
    assert [G.nodes[n]["elevation"] for n in (0, 1, 2)] == [0.0, 10.0, 0.0]
    # Con max_distance=None se vuelve al comportamiento antiguo (todos los vecinos).
    elev.smooth_elevations(G, 1, max_distance=None)
    assert G.nodes[1]["elevation"] == pytest.approx(10.0 / 3)


def test_smoothing_does_not_invert_a_short_edge_because_of_a_far_neighbour():
    # Caso de la revisión: cima a 300 m, vecino a 20 m (295 m) y otro a 1,5 km (150 m).
    # La arista de 20 m baja un 25 %; el suavizado no puede hacerla subir.
    nodes = {"top": (0, 0, 300.0), "near": (0, 0, 295.0), "far": (0, 0, 150.0)}
    edges = [("top", "near", 20), ("top", "far", 1500)]

    def grade_top_to_near(max_distance):
        G = make_graph(nodes, edges)
        elev.smooth_elevations(G, 1, max_distance)
        elev.add_edge_grades(G)
        return G["top"]["near"][0]["grade"]

    assert grade_top_to_near(None) > 0.0          # promediando con todos: pendiente invertida
    assert grade_top_to_near(30.0) == pytest.approx(0.0)   # local: la arista queda en llano
    assert grade_top_to_near(30.0) <= 0.0


def test_smoothing_report_counts_inverted_slopes():
    G = make_graph({"top": (0, 0, 300.0), "near": (0, 0, 295.0), "far": (0, 0, 150.0)},
                   [("top", "near", 20), ("top", "far", 1500)])
    for n, d in G.nodes(data=True):
        d["elevation_raw"] = d["elevation"]
    report = elev.smoothing_report(G)
    assert report["suavizado_local"]["frac_pendiente_invertida"] == 0.0
    assert report["suavizado_todos_los_vecinos"]["frac_pendiente_invertida"] > 0.0
    assert report["sin_suavizar"]["aristas"] == G.number_of_edges()


def test_smoothing_report_needs_raw_elevation():
    G = make_graph({0: (0, 0, 0.0), 1: (0, 0, 1.0)}, [(0, 1, 20)])
    with pytest.raises(ValueError):
        elev.smoothing_report(G)


def test_add_node_elevations_keeps_the_raw_elevation(monkeypatch):
    G = make_graph({0: (0, 0, 0.0), 1: (0, 0, 0.0), 2: (0, 0, 0.0)}, [(0, 1, 20), (1, 2, 20)])
    monkeypatch.setattr(elev, "sample_dem", lambda paths, xs, ys: np.array([0.0, 10.0, 0.0]))
    elev.add_node_elevations(G, "dummy.tif")
    assert G.nodes[1]["elevation_raw"] == 10.0
    assert G.nodes[1]["elevation"] == pytest.approx(10.0 / 3)


def test_grades_have_sign_and_effort_is_directional():
    G = make_graph({0: (0, 0, 0.0), 1: (0, 0, 10.0)}, [(0, 1, 100)])
    prepare(G)
    up = G[0][1][0]
    down = G[1][0][0]
    assert up["grade"] == pytest.approx(0.1)
    assert down["grade"] == pytest.approx(-0.1)
    assert up["effort"] > up["length"] > down["effort"]


def test_effort_never_below_min_factor_times_length():
    G = make_grid(6, 4, slope=0.5)  # pendiente absurda: se recorta a MAX_GRADE
    for mode in ("walk", "bike"):
        prepare(G, mode)
        fmin = elev.EFFORT_MIN_FACTOR[mode]
        assert all(d["effort"] >= fmin * d["length"] for _, _, d in G.edges(data=True))
        assert all(abs(d["grade"]) <= elev.MAX_GRADE + 1e-12 for _, _, d in G.edges(data=True))


def test_grade_stats_keys():
    G = prepare(make_grid(4, 3, slope=0.05))
    stats = elev.grade_stats(G)
    assert stats["aristas"] == G.number_of_edges()
    assert 0.0 <= stats["frac_sobre_10pct"] <= 1.0


# --- Preferencia de vías ------------------------------------------------------------------

def test_road_preference_factors_are_at_least_one():
    for mode in ("walk", "bike"):
        assert all(f >= 1.0 for f in pref.PENALTIES[mode].values())
    assert pref.highway_factor("residential", "bike") == 1.0
    assert pref.highway_factor("primary", "bike") > 1.0


def test_road_preference_handles_lists_and_graphml_strings():
    assert pref.highway_factor(["residential", "secondary"], "bike") == pref.PENALTIES["bike"]["secondary"]
    assert pref.highway_factor("['residential', 'primary']", "bike") == pref.PENALTIES["bike"]["primary"]
    assert pref.highway_factor(None, "walk") == 1.0


def test_road_preference_rejects_bonuses():
    G = make_graph({0: (0, 0, 0.0), 1: (0, 0, 0.0)}, [(0, 1, 100)])
    with pytest.raises(ValueError):
        pref.add_road_preference(G, "walk", {"walk": {"residential": 0.8}})


# --- Pesos --------------------------------------------------------------------------------

def test_combined_weight_is_effort_times_pref():
    G = make_graph({0: (0, 0, 0.0), 1: (0, 0, 10.0)}, [(0, 1, 100)])
    G[0][1][0]["highway"] = "steps"
    prepare(G, "bike")
    d = G[0][1][0]
    assert d["effort_pref"] == pytest.approx(d["effort"] * pref.PENALTIES["bike"]["steps"])


def test_check_numeric_accepts_a_valid_graph():
    weights._check_numeric(prepare(make_grid(4, 3, slope=0.05)))


def test_check_numeric_inspects_every_edge_and_node():
    # Un valor malo en la ÚLTIMA arista o nodo también debe detectarse.
    G = prepare(make_grid(4, 3, slope=0.05))
    list(G.edges(data=True))[-1][2]["effort"] = "12.5"          # texto
    with pytest.raises(TypeError):
        weights._check_numeric(G)

    G = prepare(make_grid(4, 3, slope=0.05))
    list(G.edges(data=True))[5][2]["grade"] = float("nan")       # no finito
    with pytest.raises(TypeError):
        weights._check_numeric(G)

    G = prepare(make_grid(4, 3, slope=0.05))
    last_node = list(G.nodes)[-1]
    G.nodes[last_node]["elevation"] = "3"                        # nodo con texto
    with pytest.raises(TypeError):
        weights._check_numeric(G)


# --- Análisis -----------------------------------------------------------------------------

def test_isolation_is_zero_on_flat_terrain():
    G = prepare(make_grid(10, 5, slope=0.0))
    df = analysis.isolation_index(G, radius=500, n_origins=len(G))
    assert np.allclose(df["isolation"], 0.0)


def test_isolation_is_positive_when_going_uphill():
    G = prepare(make_grid(30, 5, slope=0.10))
    df = analysis.isolation_index(G, radius=500, n_origins=len(G), primary="out")
    foot_of_the_slope = df[df["node"] == (0, 2)]["isolation"].iloc[0]
    assert foot_of_the_slope > 0.2


def test_isolation_top_of_slope_looks_accessible_going_out_but_not_coming_back():
    # Caso de la revisión: arriba de la cuesta, salir (bajar) cuesta menos que el llano,
    # pero volver (subir) cuesta más. Solo medir la salida da una falsa accesibilidad.
    G = prepare(make_grid(30, 5, slope=0.10))
    # radius=450: con 100 m por paso, 500 caería justo entre dos escalones y ocultaría el efecto.
    df = analysis.isolation_index(G, radius=450, n_origins=len(G))
    top = df[df["node"] == (29, 2)].iloc[0]
    assert top["isolation_out"] < 0.0
    assert top["isolation_in"] > 0.0
    assert top["isolation_round_trip"] > 0.0
    assert top["isolation"] == top["isolation_round_trip"]


def test_isolation_round_trip_is_never_better_than_the_best_direction():
    G = prepare(make_grid(20, 4, slope=0.08))
    df = analysis.isolation_index(G, radius=400, n_origins=len(G))
    assert (df["reach_effort_round_trip"] <= df[["reach_effort_out", "reach_effort_in"]].min(axis=1)).all()


def test_isolation_primary_selects_the_column_and_is_validated():
    G = prepare(make_grid(10, 4, slope=0.08))
    df = analysis.isolation_index(G, radius=400, n_origins=len(G), primary="out")
    assert (df["isolation"] == df["isolation_out"]).all()
    with pytest.raises(ValueError):
        analysis.isolation_index(G, primary="ida")


def test_isolation_accepts_custom_reach_function():
    G = prepare(make_grid(6, 3, slope=0.05))
    calls = []

    def reach(G_, source, radius, weight):
        calls.append(weight)
        return {source: 0.0}

    df = analysis.isolation_index(G, radius=500, n_origins=5, reach_fn=reach)
    assert len(df) == 5 and set(calls) == {"length", "effort"}


def test_route_comparison_prefers_the_flat_detour():
    # Ruta corta (200 m) pasando por un puerto de 40 m, o ruta larga (300 m) en llano.
    G = make_graph(
        {"s": (-15.50, 28.0, 0.0), "a": (-15.495, 28.0, 40.0),
         "t": (-15.49, 28.0, 0.0), "b": (-15.495, 28.001, 0.0)},
        [("s", "a", 100), ("a", "t", 100), ("s", "b", 150), ("b", "t", 150)],
    )
    prepare(G)
    df = analysis.route_comparison(G, pairs=[("s", "t")])
    row = df.iloc[0]
    assert row["length_short"] == pytest.approx(200.0)
    assert row["length_effort_route"] == pytest.approx(300.0)
    assert row["extra_length_pct"] == pytest.approx(50.0)
    assert row["extra_effort_pct"] > 70.0
    assert analysis.summarize_routes(df).shape == (3, 2)


def test_route_comparison_never_negative_extra_effort():
    G = prepare(make_grid(8, 6, slope=0.06))
    df = analysis.route_comparison(G, n_pairs=15, min_dist=100.0)
    assert len(df) > 0
    assert (df["extra_effort_pct"] >= -1e-9).all()


def test_isolation_marks_origins_with_few_reachable_nodes_as_invalid():
    G = prepare(make_grid(6, 3, slope=0.05))
    df = analysis.isolation_index(G, radius=150, n_origins=len(G), min_reach=10)
    assert not df["valid"].any()          # con 150 m solo se llega a 1-2 vecinos
    df = analysis.isolation_index(G, radius=150, n_origins=len(G), min_reach=1)
    assert df["valid"].all()


def test_summaries_ignore_invalid_origins():
    df = pd.DataFrame({
        "x": [-15.51] * 4, "y": [28.0] * 4, "elevation": [10.0, 20.0, 30.0, 40.0],
        "isolation": [0.1, 0.1, 0.1, 0.9], "valid": [True, True, True, False],
    })
    cells = analysis.summarize_by_cell(df, cell=0.05, min_nodes=3)
    assert cells.iloc[0]["n"] == 3 and cells.iloc[0]["isolation"] == pytest.approx(0.1)
    bands = analysis.summarize_by_elevation(df)
    assert bands["n"].sum() == 3


def test_isolation_zone_restricts_origins():
    G = prepare(make_grid(10, 4, slope=0.05))
    xs = sorted({d["x"] for _, d in G.nodes(data=True)})
    box = (xs[0] - 1e-6, 0.0, xs[2] + 1e-6, 90.0)   # solo las tres primeras columnas
    df = analysis.isolation_index(G, radius=300, n_origins=100, zone=box)
    assert len(df) == 12
    assert (df["x"] <= xs[2] + 1e-6).all()
    # Una función (xs, ys) -> máscara también vale como zona
    df2 = analysis.isolation_index(G, radius=300, n_origins=100,
                                   zone=lambda x, y: x <= xs[2] + 1e-6)
    assert sorted(df2["node"]) == sorted(df["node"])
    with pytest.raises(ValueError):
        analysis.isolation_index(G, zone=(0.0, 0.0, 1.0, 1.0))


def test_zone_accepts_a_shapely_polygon():
    shapely_geometry = pytest.importorskip("shapely.geometry")
    # Triángulo: (0,0), (2,0), (0,2)
    tri = shapely_geometry.Polygon([(0, 0), (2, 0), (0, 2)])
    mask = analysis._inside(tri, [0.5, 1.5, 1.5], [0.5, 0.2, 1.5])
    assert list(mask) == [True, True, False]


def test_load_zone_rejects_unknown_names_and_passes_tuples_through(monkeypatch):
    with pytest.raises(ValueError):
        analysis.load_zone("marte")
    monkeypatch.setitem(analysis.ZONES, "caja", (0.0, 0.0, 1.0, 1.0))
    assert analysis.load_zone("caja") == (0.0, 0.0, 1.0, 1.0)
    assert analysis.load_zone("isla") is None


def test_summarize_excluded_counts_invalid_origins_by_band():
    df = pd.DataFrame({
        "elevation": [10.0, 20.0, 100.0, 700.0, 800.0],
        "valid": [True, False, True, False, False],
    })
    out = analysis.summarize_excluded(df).set_index("banda")
    assert out.loc["0-50 m", "origenes"] == 2 and out.loc["0-50 m", "excluidos"] == 1
    assert out.loc["500-1000 m", "excluidos"] == 2
    assert out.loc["500-1000 m", "pct_excluidos"] == pytest.approx(100.0)
    assert out["excluidos"].sum() == 3


def test_summarize_by_elevation_bands():
    df = pd.DataFrame({
        "x": [0.0] * 5, "y": [0.0] * 5,
        "elevation": [-2.0, 10.0, 100.0, 600.0, 1500.0],
        "isolation": [0.0, 0.2, 0.3, 0.4, 0.5],
    })
    out = analysis.summarize_by_elevation(df)
    assert list(out["banda"].astype(str)) == ["0-50 m", "50-200 m", "200-500 m", "500-1000 m", ">= 1000 m"]
    assert list(out["n"]) == [2, 1, 0, 1, 1]
    assert out.iloc[0]["media"] == pytest.approx(0.1)


def test_radius_sensitivity_uses_the_same_origins():
    G = prepare(make_grid(20, 4, slope=0.08))
    out = analysis.radius_sensitivity(G, radii=(300, 450, 900), n_origins=30, min_reach=1)
    assert list(out["radius"]) == [300, 450, 900]
    assert (out["origenes"] == 30).all()
    a = analysis.isolation_index(G, radius=300, n_origins=30)
    b = analysis.isolation_index(G, radius=900, n_origins=30)
    assert list(a["node"]) == list(b["node"])


def test_sample_pairs_respects_distances():
    G = prepare(make_grid(15, 10, slope=0.02))
    pairs = analysis.sample_pairs(G, 40, min_dist=200.0, max_dist=500.0)
    assert len(pairs) == 40
    for s, t in pairs:
        d = analysis._haversine_m(G.nodes[s]["x"], G.nodes[s]["y"], G.nodes[t]["x"], G.nodes[t]["y"])
        assert 200.0 <= d <= 500.0


def test_route_comparison_with_max_dist_and_same_route_flag():
    G = prepare(make_grid(10, 6, slope=0.06))
    df = analysis.route_comparison(G, n_pairs=15, min_dist=100.0, max_dist=400.0)
    assert len(df) > 0
    assert (df["straight_m"] <= 400.0).all()
    assert df["same_route"].dtype == bool


def test_summarize_by_cell_orders_by_isolation():
    df = pd.DataFrame({
        "x": [-15.51, -15.52, -15.53, -15.41, -15.42, -15.43],  # dos celdas de 0,05 grados
        "y": [28.0] * 6,
        "elevation": [0.0] * 6,
        "isolation": [0.1, 0.1, 0.1, 0.5, 0.5, 0.5],
    })
    out = analysis.summarize_by_cell(df, cell=0.05, min_nodes=3)
    assert out.iloc[0]["isolation"] == pytest.approx(0.5)
