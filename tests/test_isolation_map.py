"""Tests del mapa de zonas aisladas (sin red: solo se genera el HTML)."""
import pytest

pytest.importorskip("folium")
pytest.importorskip("shapely")

import pandas as pd  # noqa: E402

from src.experiments import analysis, make_maps  # noqa: E402
from src.visualization import isolation_map as im  # noqa: E402
from tests.test_criteria import make_grid, prepare  # noqa: E402


def _write_results(tmp_path, tag="walk_laspalmas"):
    G = prepare(make_grid(10, 6, slope=0.06))
    iso = analysis.isolation_index(G, radius=400, n_origins=40, min_reach=5)
    routes = analysis.route_comparison(G, 15, min_dist=100.0, max_dist=600.0)
    iso.to_csv(tmp_path / f"isolation_{tag}.csv", index=False)
    routes.to_csv(tmp_path / f"route_comparison_{tag}.csv", index=False)
    return G, iso, routes


def test_find_results_prefers_unsuffixed_then_lowest_seed(tmp_path):
    assert im.find_results("walk", "laspalmas", tmp_path) is False
    _write_results(tmp_path, "walk_laspalmas_s44")
    _write_results(tmp_path, "walk_laspalmas_s42")
    assert im.find_results("walk", "laspalmas", tmp_path) == 42
    _write_results(tmp_path, "walk_laspalmas")
    assert im.find_results("walk", "laspalmas", tmp_path) is None


def test_load_results_explains_what_to_run(tmp_path):
    with pytest.raises(FileNotFoundError, match="src.experiments.analysis"):
        im.load_results("bike", "isla", 43, tmp_path)


def test_top_route_pairs_skips_identical_routes():
    routes = pd.DataFrame({"same_route": [True, False, False, False],
                           "extra_effort_pct": [9.0, 1.0, 5.0, 3.0]})
    assert list(im.top_route_pairs(routes, 2)["extra_effort_pct"]) == [5.0, 3.0]
    assert im.top_route_pairs(None, 3).empty


def test_scale_cuts_extreme_values():
    iso = pd.DataFrame({"isolation": [0.1] * 99 + [0.95], "valid": [True] * 100})
    vmin, vmax = im._scale(iso)
    assert vmin == 0.0 and vmax < 0.95


def test_isolation_map_has_layers_routes_and_copernicus_credit(tmp_path):
    G, iso, routes = _write_results(tmp_path)
    m = im.isolation_map(iso, "Prueba aislamiento", routes, G, n_routes=3)
    out = tmp_path / "mapa.html"
    m.save(str(out))
    page = out.read_text(encoding="utf-8")
    assert "Copernicus WorldDEM-30" in page
    assert "OpenStreetMap contributors" in page
    assert "Prueba aislamiento" in page
    assert "Zonas de ~1 km" in page or "Zonas de ~1 km".encode("unicode_escape").decode() in page


def test_layer_control_comes_after_every_layer(tmp_path):
    # Si el control de capas se escribe antes que alguna capa, el navegador no lo muestra
    G, iso, routes = _write_results(tmp_path)
    m = im.isolation_map(iso, "t", routes, G, n_routes=3)
    page = m.get_root().render()
    control = page.rfind("L.control.layers")
    assert control != -1
    layer_vars = [c.get_name() for c in m._children.values()
                  if isinstance(c, im.folium.FeatureGroup)]
    assert len(layer_vars) >= 3
    for name in layer_vars:
        assert page.find(f"var {name}") < control, name


def test_make_maps_isolation_uses_available_results(tmp_path, monkeypatch, capsys):
    _write_results(tmp_path, "walk_laspalmas_s42")
    monkeypatch.setattr(make_maps, "DATA_DIR", tmp_path)          # sin grafo con esfuerzo
    saved = []
    made = make_maps.map_isolation_all(lambda m, name: saved.append(name), tmp_path)
    assert made == 1 and saved == ["aislamiento_walk_laspalmas.html"]
    assert "se salta" in capsys.readouterr().out                  # avisa de los que faltan
