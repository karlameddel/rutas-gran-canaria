"""Descarga y carga de la red viaria de Gran Canaria (con caché en disco)."""
from pathlib import Path

import networkx as nx
import osmnx as ox

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
PLACE = "Gran Canaria, Spain"

# Velocidades fijas para redes no motorizadas (km/h)
SPEEDS_KPH = {"walk": 5, "bike": 15}


def load_graph(network_type: str = "drive", force_download: bool = False) -> nx.MultiDiGraph:
    """Devuelve el grafo con los pesos 'length' (m) y 'travel_time' (s).

    network_type: "drive", "walk" o "bike".
    La primera vez lo descarga de OpenStreetMap (tarda unos minutos);
    después lo lee de data/.
    """
    DATA_DIR.mkdir(exist_ok=True)
    path = DATA_DIR / f"gran_canaria_{network_type}.graphml"

    if path.exists() and not force_download:
        return ox.load_graphml(path)

    G = ox.graph_from_place(PLACE, network_type=network_type)

    if network_type == "drive":
        G = ox.routing.add_edge_speeds(G)          # usa maxspeed de OSM o la imputa
    else:
        nx.set_edge_attributes(G, SPEEDS_KPH[network_type], "speed_kph")
    G = ox.routing.add_edge_travel_times(G)

    ox.save_graphml(G, path)
    return G
