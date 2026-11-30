# Rutas óptimas en Gran Canaria

Proyecto D2: búsqueda de rutas óptimas sobre la red viaria real de Gran Canaria (OpenStreetMap + OSMnx).

Equipo: Sara, María y Karla.

## Instalación

    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt

La primera vez que se carga el grafo se descarga de OpenStreetMap (tarda unos minutos) y se guarda en `data/`, que no se sube a GitHub.

## Interfaz común

Todos los algoritmos tienen esta firma:

    def nombre(G, source, target, weight="length") -> RouteResult

- `weight`: `"length"` (metros) o `"travel_time"` (segundos).
- `RouteResult` (en `src/algorithms/common.py`) devuelve `path`, `cost` y `expanded`.
- `expanded` = nº de nodos sacados de la cola de prioridad. En Bellman-Ford, nº de relajaciones de aristas.
- Para cargar el grafo: `from src.data.graph_loader import load_graph` y luego `load_graph("drive")`, `load_graph("walk")` o `load_graph("bike")`.

## Reparto

Cada una tiene la misma carga: un bloque de código obligatorio, un extra opcional y una parte de la memoria.

| | Sara | María | Karla |
|---|---|---|---|
| **Código** | Dijkstra, búsqueda bidireccional y Bellman-Ford | A* con 2–3 heurísticas admisibles y benchmark de miles de consultas (nodos expandidos y tiempo) | Pendiente (elevación), preferencia de vías y rutas en bici/a pie |
| **Visualización** | Mapa folium con las rutas de cada algoritmo | Gráficas del benchmark (matplotlib) | Mapa folium comparando criterios (coche vs bici vs a pie, llano vs directo) |
| **Archivos** | `dijkstra.py`, `bidirectional.py`, `bellman_ford.py`, `map_visualizer.py` | `astar.py`, `benchmark.py` | `src/criteria/elevation.py`, `src/criteria/road_preference.py` |
| **Extra (si hay tiempo)** | Rutas dependientes de la hora del día | Contraction hierarchies | Multimodal a pie + guagua (GTFS) |
| **Memoria** | Introducción y explicación de los algoritmos clásicos | A*, heurísticas y resultados experimentales | Datos (OSM, elevación), criterios y conclusiones |
| **Revisa los PR de** | María | Karla | Sara |

**Juntas:** base común (`graph_loader.py`, `common.py`), análisis final y presentación.

Las funciones de dibujo de `map_visualizer.py` (Sara) las reutiliza Karla para sus mapas, para no duplicar código.

## Cómo trabajamos

- Cada una en su rama (`dijkstra`, `astar`, `elevacion`…). Nada va directo a `main`.
- Cada PR lo revisa la persona indicada en la tabla antes de hacer merge.
- Si alguien necesita cambiar la interfaz común (`common.py`), se avisa a las otras dos antes.
