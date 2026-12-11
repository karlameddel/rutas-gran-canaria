# Rutas óptimas en Gran Canaria

**Caminos mínimos sobre la red viaria real de la isla y cuánto aísla la pendiente a quien va a pie o en bici.**

![Python](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![Tests](https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white)
![Datos](https://img.shields.io/badge/datos-OpenStreetMap%20%C2%B7%20Copernicus%20DEM-7EBC6F)
![Asignatura](https://img.shields.io/badge/ULPGC-Optimizaci%C3%B3n%20y%20Heur%C3%ADstica-003366)

Proyecto de *Optimización y Heurística* (Grado en Ciencia e Ingeniería de Datos, ULPGC, curso 2026–2027).
Autoras: **Sara Carrizosa**, **María Báez** y **Karla Mederos**.

---

## Nos planteamos lo siguiente:

> ¿Qué zonas de Gran Canaria (con Las Palmas de Gran Canaria como caso de estudio) quedan **aisladas** para una persona a pie o en bici por culpa de la pendiente, y cuánto esfuerzo extra supone la ruta más corta frente a la de menor esfuerzo?

Para responderla hemos implementado desde cero los algoritmos clásicos de caminos mínimos, los hemos comparado sobre la red real de la isla y les hemos añadido un criterio de **esfuerzo** calculado a partir de la elevación del terreno.

## Lo más interesante

| | |
|---|---|
| **La altitud aísla** | A pie, con el esfuerzo de recorrer 1,5 km en llano (ida y vuelta), se alcanza un **9 %** menos de lugares en la costa y un **28 %** menos por encima de los 1000 m. |
| **En la ciudad, lo que aísla es la ladera** | En Las Palmas de Gran Canaria, los barrios del escalón entre la ciudad baja y Ciudad Alta (El Batán, Guiniguada, Las Rehoyas, Tomás Morales, Schamann) pierden hasta un **36 %**, más que las zonas altas, que son más llanas. |
| **Elegir ruta apenas compensa** | La ruta más corta cuesta de media solo un **1 %** más de esfuerzo que la de menor esfuerzo a pie, y un **5 %** en bici. La cuesta se paga casi siempre. |
| **ALT es la heurística más robusta** | Al minimizar el esfuerzo, A* con la distancia en línea recta solo ahorra un 21 % de nodos; con ALT (8 *landmarks*) ahorra un **83 %**. |
| **Todo validado** | Los cuatro algoritmos dan el mismo coste que NetworkX en todas las consultas, y los resultados se mantienen con varias semillas, presupuestos y parámetros. |

El análisis completo, con sus limitaciones, está en la memoria del proyecto, en [`docs/memoria/`](docs/memoria/).

## Qué hay dentro

**Algoritmos** (`src/algorithms/`), todos escritos desde cero con la misma interfaz:

| Algoritmo | Fichero | Idea |
|---|---|---|
| Dijkstra | `dijkstra.py` | Cola de prioridad con descarte perezoso y parada en el destino |
| Dijkstra bidireccional | `bidirectional.py` | Busca a la vez desde el origen y desde el destino; para cuando las dos fronteras ya no pueden mejorar el mejor camino |
| Bellman-Ford | `bellman_ford.py` | Rondas de relajación con parada anticipada; detecta ciclos negativos |
| A* | `astar.py`, `heuristics.py` | Heurística nula, geodésica escalada y ALT (*landmarks* aleatorios o lejanos) |
| Isócronas | `isochrones.py` | Dijkstra con corte: todo lo alcanzable con un presupuesto |

**Criterios de coste** (`src/criteria/`, `src/data/weights.py`):

- **Distancia** (m) y **tiempo de viaje** (s).
- **Esfuerzo** (metros equivalentes en llano): pendiente de cada tramo a partir del modelo de elevación Copernicus GLO-30, con el modelo energético de Minetti et al. (2002) a pie y un modelo propio en bici.
- **Preferencia por tipo de vía**: penalizaciones (siempre ≥ 1) a autovías, escaleras, etc.

**Experimentos** (`src/experiments/`, `src/multicriteria/`):

- Benchmark de A* y sus heurísticas, con verificación frente a NetworkX.
- Frente de Pareto distancia/esfuerzo por suma ponderada.
- Índice de aislamiento, comparación de rutas y análisis de sensibilidad.

**Mapas interactivos** (`src/visualization/`): rutas, isócronas y zonas aisladas con folium.

## Cómo encaja todo

```mermaid
flowchart LR
    OSM["OpenStreetMap"] -->|load_graph| G["Grafo drive / walk / bike"]
    DEM["Copernicus GLO-30"] --> W
    G --> W["weights.prepare_graph<br/>pendiente y esfuerzo"]
    G --> ALG["Algoritmos"]
    W --> ALG
    ALG --> B["Benchmark y Pareto"]
    ALG --> AN["Aislamiento y rutas"]
    AN --> S["Sensibilidad"]
    B --> R["results/ (CSV y figuras)"]
    AN --> R
    S --> R
    R --> M["Mapas interactivos"]
```

## Instalación

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows (PowerShell): .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Probado con Python 3.12 (tests) y 3.13 (benchmark). Las versiones de las librerías están fijadas en `requirements.txt`.

### Datos

Los datos no están en el repositorio porque pesan mucho. Se guardan en `data/`:

- **Red viaria:** se descarga sola de OpenStreetMap la primera vez que se carga un grafo (unos minutos).
- **Modelo de elevación:** dos teselas de Copernicus GLO-30, necesarias solo para el criterio de esfuerzo.

Cómo obtenerlos, sus licencias y el preprocesado están en [`DATA_SOURCES.md`](DATA_SOURCES.md).

## Uso rápido

```python
import osmnx as ox

from src.data.graph_loader import load_graph
from src.algorithms.dijkstra import dijkstra
from src.algorithms.astar import astar
from src.algorithms.heuristics import build_heuristic
from src.visualization.map_visualizer import routes_map, save_map

G = load_graph("drive")                                   # coche; también "walk" y "bike"
origen = ox.distance.nearest_nodes(G, X=-15.414, Y=28.101)    # Vegueta (aprox.)
destino = ox.distance.nearest_nodes(G, X=-15.454, Y=28.072)   # Campus de Tafira (aprox.)

r1 = dijkstra(G, origen, destino, weight="length")
alt = build_heuristic(G, weight="length", kind="alt_8")   # se construye una vez y se reutiliza
r2 = astar(G, origen, destino, weight="length", heuristic=alt)

print(r1.cost, r1.expanded)    # mismo coste...
print(r2.cost, r2.expanded)    # ...con muchos menos nodos expandidos

save_map(routes_map(G, {"Dijkstra": r1, "A* (ALT)": r2}), "results/maps/mi_ruta.html")
```

Todos los algoritmos tienen la firma `algoritmo(G, origen, destino, weight)` y devuelven un `RouteResult` con `path`, `cost` y `expanded`. El peso puede ser `"length"`, `"travel_time"` o `"effort"` (este último, sobre el grafo con esfuerzo: `from src.data.weights import prepare_graph; G = prepare_graph("walk")`).

## Reproducir los resultados

**1. Grafo con pendiente y esfuerzo** (solo la primera vez; se guarda en `data/`):

```bash
python -m src.data.weights --mode walk --dem data/GLO30_N27_00_W016_00.tif data/GLO30_N28_00_W016_00.tif
python -m src.data.weights --mode bike --dem data/GLO30_N27_00_W016_00.tif data/GLO30_N28_00_W016_00.tif
```

**2. Comparación de algoritmos** (y sus figuras):

```bash
# Red de coche, todos los algoritmos (Tablas 3 y 4 de la memoria)
python -m src.experiments.benchmark --network drive --weight length --queries 2000 --repeats 3 --all
python -m src.experiments.benchmark --network drive --weight travel_time --queries 2000 --repeats 3 --all
python -m src.experiments.make_figures results/benchmark_drive_length.csv
python -m src.experiments.make_figures results/benchmark_drive_travel_time.csv

# Red a pie, heurísticas de A* con distancia y con esfuerzo (Tabla 5)
python -m src.experiments.benchmark --graphml data/gran_canaria_walk_effort.graphml --network walk --weight length --queries 200 --repeats 3
python -m src.experiments.benchmark --graphml data/gran_canaria_walk_effort.graphml --network walk --weight effort --queries 200 --repeats 3
```

`--all` añade Dijkstra, la búsqueda bidireccional y Bellman-Ford a las variantes de A* (Bellman-Ford solo se ejecuta en unas pocas consultas, porque es mucho más lento).

**3. Zonas aisladas y comparación de rutas:**

```bash
python -m src.experiments.analysis --mode walk --radii 500 1000 1500 3000 --seeds 42 43 44 --algo dijkstra
python -m src.experiments.analysis --mode walk --zone laspalmas --seeds 42 43 44 --algo dijkstra
python -m src.experiments.analysis --mode bike --seeds 42 43 44 --algo dijkstra
```

`--algo dijkstra` usa nuestros algoritmos en lugar de NetworkX (los resultados son idénticos).

**4. Sensibilidad a los supuestos propios** (modelo de bici y penalizaciones por tipo de vía):

```bash
python -m src.experiments.sensitivity --mode bike --study bici
python -m src.experiments.sensitivity --mode walk --study vias
```

**5. Frente de Pareto** (los tres casos de la memoria, 101 valores de α):

```bash
python -m src.multicriteria.pareto data/gran_canaria_walk_effort.graphml 4377598865 436051871 --steps 101 --output results/pareto/walk_case1.csv
python -m src.multicriteria.pareto data/gran_canaria_walk_effort.graphml 1406182450 363427956 --steps 101 --output results/pareto/walk_case2.csv
python -m src.multicriteria.pareto data/gran_canaria_bike_effort.graphml 2837729837 12294778317 --steps 101 --output results/pareto/bike_case1.csv
python -m src.experiments.make_figures results/pareto/walk_case1.csv --pareto
```

`bike_case1.csv` es el caso 3 (en bicicleta) de la memoria.

**6. Mapas interactivos** (en `results/maps/`, se abren con el navegador):

```bash
python -m src.experiments.make_maps
python -m src.experiments.make_maps --only aislamiento
```

Generan la misma ruta con cada algoritmo, la ruta más corta frente a la más rápida, la misma consulta en coche, a pie y en bici, isócronas a 5, 10, 15 y 20 minutos, la ruta más corta frente a la de menor esfuerzo y los mapas de zonas aisladas.

Las tablas y CSV se guardan en `results/`. Todas las consultas se sortean con semillas fijas (`src/config.py`).

## Tests

```bash
python -m pytest                      # todo, incluidas las redes reales si están descargadas
python -m pytest -m "not real_graph"  # solo los rápidos (unos segundos)
```

Los tests comparan cada algoritmo con NetworkX en grafos pequeños hechos a mano, en grafos aleatorios (con arcos paralelos y de longitud cero) y en la red real, y comprueban el modelo de esfuerzo, sus cotas inferiores y los mapas.

## Decisiones de diseño

- **Arcos paralelos:** entre dos nodos siempre se usa el arco más barato según el peso elegido, igual en los algoritmos y en los mapas.
- **Nodos expandidos:** nodos sacados de la cola de prioridad, sin contar las entradas obsoletas. En Bellman-Ford se cuentan relajaciones, así que no es comparable con el resto.
- **Heurística geodésica:** la distancia en línea recta se escala con la menor relación peso/distancia de los arcos del grafo, así que es admisible para cualquier peso (distancia, tiempo o esfuerzo).
- **ALT:** distancias precalculadas desde y hacia cada *landmark*, porque el grafo es dirigido. Se comparan *landmarks* aleatorios y lejanos (cada uno, el más alejado de los ya elegidos).
- **Pareto:** suma ponderada `(1 − α)·distancia + α·esfuerzo` (α = 0, solo distancia; α = 1, solo esfuerzo). Solo encuentra las soluciones soportadas, así que el frente es aproximado.
- **Pendiente:** elevación de cada nodo suavizada con sus vecinos a 30 m o menos, y pendiente de cada tramo recortada a ±30 %.
- **Penalizaciones por tipo de vía:** siempre ≥ 1, para que no haya costes negativos que rompan Dijkstra y A*.
- **Índice de aislamiento:** compara los lugares alcanzables **yendo y volviendo** con el mismo presupuesto de distancia y de esfuerzo. Medir solo la ida haría parecer muy accesibles las zonas altas, porque bajar cuesta menos.

## Estructura

```
├── src/
│   ├── algorithms/      Dijkstra, bidireccional, Bellman-Ford, A*, heurísticas, isócronas
│   ├── criteria/        elevación, pendiente, esfuerzo y preferencia de vías
│   ├── data/            carga de grafos y grafo con esfuerzo
│   ├── experiments/     benchmark, aislamiento, sensibilidad, figuras y mapas
│   ├── multicriteria/   frente de Pareto
│   ├── visualization/   mapas con folium
│   └── config.py        semillas y parámetros de los experimentos
├── tests/               pruebas automáticas (pytest)
├── docs/memoria/        memoria del proyecto y referencias
├── data/                grafos y modelo de elevación (no se suben)
├── results/             CSV, figuras y mapas generados
├── DATA_SOURCES.md      origen, licencia y preprocesado de los datos
└── requirements.txt
```

## Datos y créditos

- Red viaria y límites: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, bajo licencia ODbL.
- Elevación: produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.
- Grafos construidos con [OSMnx](https://github.com/gboeing/osmnx) (Boeing, 2017) y validados con NetworkX.

Las referencias bibliográficas están en [`docs/memoria/referencias.md`](docs/memoria/referencias.md).
