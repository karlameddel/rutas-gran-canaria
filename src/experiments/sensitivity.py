"""Análisis de sensibilidad: ¿aguantan los resultados si cambian los supuestos propios?

Dos supuestos del proyecto no salen de la bibliografía:

* los parámetros del modelo de esfuerzo en **bici** (``elevation.BIKE_PARAMS``);
* las **penalizaciones por tipo de vía** (``road_preference.PENALTIES``).

Este módulo repite el índice de aislamiento y la comparación de rutas con varios escenarios,
con los MISMOS orígenes y los MISMOS pares en todos, para que las diferencias se deban solo
al supuesto que cambia. El esfuerzo se recalcula a partir de la pendiente ya guardada en el
grafo (no hace falta volver a leer el MDT) y al terminar el grafo vuelve a su estado inicial.

Escenarios:

* ``bici``: modelo base, uno más suave, uno más duro y uno sin ayuda en las bajadas.
  Solo con ``--mode bike``.
* ``vias``: sin penalizaciones, las de por defecto y el doble. Usa ``effort_pref``
  (= esfuerzo × penalización) como peso, con ``--mode walk`` o ``--mode bike``.

Uso (desde la raíz del repo, con el grafo ya preparado):

    python -m src.experiments.sensitivity --mode bike --study bici
    python -m src.experiments.sensitivity --mode walk --study vias
    python -m src.experiments.sensitivity --mode bike --study vias --zone laspalmas
"""
from __future__ import annotations

import pandas as pd

from src.config import SEED
from src.criteria import elevation as elev
from src.criteria import road_preference as pref
from src.data.weights import add_combined_weights
from src.experiments import analysis

# Escenarios del modelo de bici: parámetros que cambian respecto a BIKE_PARAMS.
BIKE_SCENARIOS = {
    "base": {},
    "suave": {"up": 20.0, "down": 10.0, "floor": 0.5},
    "duro": {"up": 50.0, "down": 20.0, "floor": 0.3},
    "sin_ayuda_en_bajada": {"down": 0.0},
}

# Escenarios de penalización por tipo de vía: factor = 1 + escala · (factor por defecto − 1).
ROAD_SCENARIOS = {
    "sin_penalizacion": 0.0,
    "base": 1.0,
    "doble": 2.0,
}

STUDIES = ("bici", "vias")


def _apply(G, mode: str, bike: dict | None, road_scale: float) -> None:
    """Recalcula ``effort``, ``pref_factor`` y ``effort_pref`` con un escenario."""
    elev.add_edge_effort(G, mode, params=bike or None)
    pref.add_road_preference(G, mode, pref.scaled_penalties(road_scale))
    add_combined_weights(G)


def _scenarios(study: str, mode: str) -> list[tuple[str, dict, float, str]]:
    """(nombre, parámetros de bici, escala de penalizaciones, peso) de cada escenario."""
    if study == "bici":
        if mode != "bike":
            raise ValueError("El estudio 'bici' solo tiene sentido con mode='bike'.")
        return [(name, p, 1.0, "effort") for name, p in BIKE_SCENARIOS.items()]
    if study == "vias":
        return [(name, {}, k, "effort_pref") for name, k in ROAD_SCENARIOS.items()]
    raise ValueError(f"study debe ser uno de {STUDIES} (recibido: {study!r})")


def _scenario_row(name, bike, scale, weight, iso, cmp_) -> dict:
    v = analysis._valid(iso)["isolation"]
    row = {
        "escenario": name,
        "peso": weight,
        "bici_up": elev.bike_params(bike)["up"],
        "bici_down": elev.bike_params(bike)["down"],
        "bici_floor": elev.bike_params(bike)["floor"],
        "escala_vias": scale,
        "origenes": len(iso),
        "validos": int(len(v)),
        "aislamiento_media": float(v.mean()) if len(v) else float("nan"),
        "aislamiento_mediana": float(v.median()) if len(v) else float("nan"),
        "aislamiento_p75": float(v.quantile(0.75)) if len(v) else float("nan"),
    }
    if not cmp_.empty:
        row.update({
            "pares": len(cmp_),
            "misma_ruta_pct": 100.0 * float(cmp_["same_route"].mean()),
            "esfuerzo_extra_media": float(cmp_["extra_effort_pct"].mean()),
            "esfuerzo_extra_p90": float(cmp_["extra_effort_pct"].quantile(0.9)),
            "distancia_extra_media": float(cmp_["extra_length_pct"].mean()),
        })
    return row


def run_sensitivity(
    G,
    mode: str,
    study: str,
    radius: float = 1500.0,
    n_origins: int = 1000,
    n_pairs: int = 200,
    max_dist: float | None = None,
    seed: int = SEED,
    zone=None,
    min_reach: int = analysis.MIN_REACH,
    reach_fn=None,
    route_fn=None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Ejecuta los escenarios de ``study`` y devuelve dos tablas:

    * una fila por escenario (aislamiento medio, rutas...);
    * aislamiento medio por banda de altitud y escenario (formato largo).

    Todos los escenarios usan los mismos orígenes (misma ``seed``) y los mismos pares. El
    grafo se deja como estaba (escenario base) aunque algo falle por el camino.
    """
    scenarios = _scenarios(study, mode)
    if max_dist is None:
        max_dist = analysis.MAX_DIST[mode]
    pairs = analysis.sample_pairs(G, n_pairs, seed, 500.0, max_dist, zone)
    rows, bands = [], []
    try:
        for name, bike, scale, weight in scenarios:
            _apply(G, mode, bike, scale)
            iso = analysis.isolation_index(
                G, radius, n_origins, seed, weight=weight, zone=zone,
                min_reach=min_reach, reach_fn=reach_fn,
            )
            cmp_ = analysis.route_comparison(
                G, effort=weight, route_fn=route_fn, pairs=pairs,
            )
            rows.append(_scenario_row(name, bike, scale, weight, iso, cmp_))
            by_elev = analysis.summarize_by_elevation(iso)
            by_elev.insert(0, "escenario", name)
            bands.append(by_elev)
    finally:
        _apply(G, mode, {}, 1.0)
    return pd.DataFrame(rows), pd.concat(bands, ignore_index=True)


def main() -> None:
    import argparse

    p = argparse.ArgumentParser(description="Sensibilidad a los supuestos del modelo.")
    p.add_argument("--mode", choices=["walk", "bike"], default="bike")
    p.add_argument("--study", choices=STUDIES, default="bici")
    p.add_argument("--zone", choices=list(analysis.ZONES), default="isla")
    p.add_argument("--radius", type=float, default=1500.0)
    p.add_argument("--origins", type=int, default=1000)
    p.add_argument("--pairs", type=int, default=200)
    p.add_argument("--max-dist", type=float, default=None)
    p.add_argument("--min-reach", type=int, default=analysis.MIN_REACH)
    p.add_argument("--seed", type=int, default=SEED)
    p.add_argument("--algo", choices=["networkx", "dijkstra"], default="networkx")
    a = p.parse_args()

    from src.data.weights import prepare_graph

    G = prepare_graph(a.mode)
    reach_fn, route_fn = analysis.algorithm_functions(a.algo)
    zone = analysis.load_zone(a.zone)
    summary, bands = run_sensitivity(
        G, a.mode, a.study, a.radius, a.origins, a.pairs, a.max_dist, a.seed, zone,
        a.min_reach, reach_fn, route_fn,
    )
    analysis.RESULTS_DIR.mkdir(exist_ok=True)
    tag = f"{a.study}_{a.mode}_{a.zone}"
    summary.to_csv(analysis.RESULTS_DIR / f"sensitivity_{tag}.csv", index=False)
    bands.to_csv(analysis.RESULTS_DIR / f"sensitivity_elevation_{tag}.csv", index=False)

    cols = ["escenario", "validos", "aislamiento_media", "aislamiento_mediana",
            "misma_ruta_pct", "esfuerzo_extra_media", "esfuerzo_extra_p90"]
    print(f"Sensibilidad '{a.study}' ({a.mode}, {a.zone}, R = {a.radius:g} m, semilla {a.seed}):")
    print(summary[[c for c in cols if c in summary]].round(3).to_string(index=False))
    print("\nAislamiento medio por banda de altitud:")
    print(bands.pivot(index="banda", columns="escenario", values="media")
          [[s for s in summary["escenario"]]].round(3).to_string())


if __name__ == "__main__":
    main()
