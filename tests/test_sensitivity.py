"""Tests del modelo de bici con parámetros, de las penalizaciones escaladas, del análisis de
sensibilidad y del resumen con varias semillas."""
import numpy as np
import pandas as pd
import pytest

from src.criteria import elevation as elev
from src.criteria import road_preference as pref
from src.experiments import analysis, sensitivity
from tests.test_criteria import make_grid, prepare


# --- Modelo de bici con parámetros ---------------------------------------------------------

def test_default_bike_params_give_the_same_factor():
    g = np.linspace(-0.3, 0.3, 61)
    assert np.allclose(elev.effort_factor(g, "bike"), elev.effort_factor(g, "bike", params={}))
    assert elev.effort_factor(0.05, "bike") == pytest.approx(1 + 35 * 0.05)


def test_bike_params_change_the_factor():
    assert elev.effort_factor(0.05, "bike", params={"up": 20}) == pytest.approx(2.0)
    assert elev.effort_factor(-0.02, "bike", params={"down": 10}) == pytest.approx(0.8)
    assert elev.effort_factor(-0.3, "bike", params={"floor": 0.6}) == pytest.approx(0.6)
    # Sin ayuda en bajada: cualquier bajada cuesta como el llano
    assert elev.effort_factor(-0.2, "bike", params={"down": 0}) == pytest.approx(1.0)


@pytest.mark.parametrize("bad", [{"up": -1}, {"down": -1}, {"floor": 0}, {"floor": 1.5},
                                 {"subida": 3}])
def test_invalid_bike_params_are_rejected(bad):
    with pytest.raises(ValueError):
        elev.effort_factor(0.1, "bike", params=bad)


def test_walk_model_does_not_take_params():
    with pytest.raises(ValueError):
        elev.effort_factor(0.1, "walk", params={"up": 20})
    with pytest.raises(ValueError):
        elev.min_effort_factor("walk", params={"up": 20})


@pytest.mark.parametrize("params", list(sensitivity.BIKE_SCENARIOS.values()))
def test_min_factor_is_exact_for_every_scenario(params):
    g = np.linspace(-elev.MAX_GRADE, elev.MAX_GRADE, 20001)
    dense = float(np.min(elev.effort_factor(g, "bike", params=params)))
    bound = elev.min_effort_factor("bike", params=params)
    assert bound <= dense
    assert bound == pytest.approx(dense, rel=1e-9)


def test_add_edge_effort_with_params_uses_stored_grade():
    G = prepare(make_grid(4, 2, slope=0.05), "bike")
    elev.add_edge_effort(G, "bike", params={"up": 20})
    up = G[(0, 0)][(1, 0)][0]
    assert up["effort"] == pytest.approx(up["length"] * (1 + 20 * up["grade"]))


# --- Penalizaciones escaladas --------------------------------------------------------------

def test_scaled_penalties():
    assert all(f == 1.0 for t in pref.scaled_penalties(0).values() for f in t.values())
    assert pref.scaled_penalties(1) == pref.PENALTIES
    base = pref.PENALTIES["bike"]["primary"]
    assert pref.scaled_penalties(2)["bike"]["primary"] == pytest.approx(1 + 2 * (base - 1))
    with pytest.raises(ValueError):
        pref.scaled_penalties(-0.5)


# --- Sensibilidad -------------------------------------------------------------------------

def _road_grid(mode):
    G = make_grid(14, 8, slope=0.06)
    for j, (u, v, d) in enumerate(G.edges(data=True)):
        d["highway"] = "primary" if j % 3 == 0 else "residential"
    return prepare(G, mode)


def _snapshot(G):
    return [(d["effort"], d["pref_factor"], d["effort_pref"]) for _, _, d in G.edges(data=True)]


def test_bike_sensitivity_rows_order_and_restores_the_graph():
    G = _road_grid("bike")
    before = _snapshot(G)
    summary, bands = sensitivity.run_sensitivity(
        G, "bike", "bici", radius=500, n_origins=60, n_pairs=20, max_dist=900, min_reach=1)
    assert list(summary["escenario"]) == list(sensitivity.BIKE_SCENARIOS)
    assert _snapshot(G) == before                      # el grafo vuelve a su estado
    m = summary.set_index("escenario")["aislamiento_media"]
    # Más duro, más aislamiento (en la rejilla, suave y base pueden empatar: pasos de 100 m)
    assert m["suave"] <= m["base"] <= m["duro"]
    assert m["suave"] < m["duro"]
    assert set(bands["escenario"]) == set(sensitivity.BIKE_SCENARIOS)


def test_bike_sensitivity_base_matches_the_normal_analysis():
    G = _road_grid("bike")
    summary, _ = sensitivity.run_sensitivity(
        G, "bike", "bici", radius=500, n_origins=60, n_pairs=20, max_dist=900, min_reach=1)
    iso = analysis.isolation_index(G, 500, 60, min_reach=1)
    expected = analysis._valid(iso)["isolation"].mean()
    assert summary.set_index("escenario").loc["base", "aislamiento_media"] == \
        pytest.approx(expected)


@pytest.mark.parametrize("mode", ["walk", "bike"])
def test_road_sensitivity(mode):
    G = _road_grid(mode)
    before = _snapshot(G)
    summary, _ = sensitivity.run_sensitivity(
        G, mode, "vias", radius=500, n_origins=60, n_pairs=20, max_dist=900, min_reach=1)
    assert list(summary["escenario"]) == list(sensitivity.ROAD_SCENARIOS)
    assert (summary["peso"] == "effort_pref").all()
    assert _snapshot(G) == before
    m = summary.set_index("escenario")["aislamiento_media"]
    assert m["sin_penalizacion"] <= m["base"] <= m["doble"]


def test_bike_study_needs_bike_mode():
    G = _road_grid("walk")
    with pytest.raises(ValueError):
        sensitivity.run_sensitivity(G, "walk", "bici", n_origins=5, n_pairs=2)


def test_sensitivity_cli(tmp_path, monkeypatch, capsys):
    G = _road_grid("bike")
    import src.data.weights as weights
    monkeypatch.setattr(weights, "prepare_graph", lambda mode: G)
    monkeypatch.setattr(analysis, "RESULTS_DIR", tmp_path)
    monkeypatch.setattr("sys.argv", ["x", "--mode", "bike", "--study", "bici", "--origins", "40",
                                     "--radius", "500", "--pairs", "10", "--max-dist", "900",
                                     "--min-reach", "1", "--algo", "dijkstra"])
    sensitivity.main()
    assert (tmp_path / "sensitivity_bici_bike_isla.csv").exists()
    assert (tmp_path / "sensitivity_elevation_bici_bike_isla.csv").exists()
    assert "duro" in capsys.readouterr().out


# --- Varias semillas ------------------------------------------------------------------------

def test_different_seeds_give_different_origins_and_same_seed_is_reproducible():
    G = prepare(make_grid(12, 6, slope=0.06))
    a = analysis.isolation_index(G, 400, 20, seed=1, min_reach=1)
    b = analysis.isolation_index(G, 400, 20, seed=2, min_reach=1)
    c = analysis.isolation_index(G, 400, 20, seed=1, min_reach=1)
    assert list(a["node"]) != list(b["node"])
    pd.testing.assert_frame_equal(a, c)


def test_summarize_seeds_and_spread():
    G = prepare(make_grid(12, 6, slope=0.06))
    runs = []
    for seed in (1, 2, 3):
        iso = analysis.isolation_index(G, 400, 20, seed=seed, min_reach=1)
        cmp_ = analysis.route_comparison(G, 10, seed, min_dist=100.0, max_dist=600.0)
        runs.append((seed, iso, cmp_))
    per_seed = analysis.summarize_seeds(runs)
    assert list(per_seed["seed"]) == [1, 2, 3]
    s = analysis.spread(per_seed)
    assert s.loc["aislamiento_media", "min"] <= s.loc["aislamiento_media", "mean"] \
        <= s.loc["aislamiento_media", "max"]
    assert "seed" not in s.index


def test_analysis_cli_with_several_seeds(tmp_path, monkeypatch, capsys):
    G = prepare(make_grid(16, 8, slope=0.06))
    import src.data.weights as weights
    monkeypatch.setattr(weights, "prepare_graph", lambda mode: G)
    monkeypatch.setattr(analysis, "RESULTS_DIR", tmp_path)
    monkeypatch.setattr("sys.argv", ["x", "--seeds", "1", "2", "--origins", "30", "--radius",
                                     "500", "--radii", "300", "600", "--pairs", "10",
                                     "--max-dist", "900", "--min-reach", "1"])
    analysis.main()
    names = {p.name for p in tmp_path.iterdir()}
    assert {"isolation_walk_isla_s1.csv", "isolation_walk_isla_s2.csv",
            "seeds_walk_isla.csv", "seeds_elevation_walk_isla.csv",
            "isolation_radius_walk_isla.csv"} <= names
    assert "Resumen de 2 semillas" in capsys.readouterr().out


def test_analysis_cli_single_seed_keeps_old_file_names(tmp_path, monkeypatch):
    G = prepare(make_grid(12, 6, slope=0.06))
    import src.data.weights as weights
    monkeypatch.setattr(weights, "prepare_graph", lambda mode: G)
    monkeypatch.setattr(analysis, "RESULTS_DIR", tmp_path)
    monkeypatch.setattr("sys.argv", ["x", "--origins", "20", "--radius", "400", "--pairs", "5",
                                     "--max-dist", "700", "--min-reach", "1"])
    analysis.main()
    names = {p.name for p in tmp_path.iterdir()}
    assert "isolation_walk_isla.csv" in names and "seeds_walk_isla.csv" not in names
