"""Interfaz común para todos los algoritmos de caminos mínimos."""
from dataclasses import dataclass
import math


@dataclass
class RouteResult:
    path: list            # lista de nodos de origen a destino ([] si no hay camino)
    cost: float           # coste total: metros si peso="length", segundos si peso="travel_time"
    expanded: int         # nº de nodos expandidos (sacados de la cola y cerrados)

    @property
    def found(self) -> bool:
        return math.isfinite(self.cost)


def edge_weight(G, u, v, weight: str) -> float:
    """Peso de la arista u->v. El grafo de OSMnx es un MultiDiGraph y puede
    haber varias aristas entre los mismos nodos: nos quedamos con la mínima."""
    return min(data[weight] for data in G[u][v].values())


def reconstruct_path(parents: dict, source, target) -> list:
    """Reconstruye el camino a partir del diccionario de padres."""
    if target != source and target not in parents:
        return []
    path = [target]
    while path[-1] != source:
        path.append(parents[path[-1]])
    path.reverse()
    return path
