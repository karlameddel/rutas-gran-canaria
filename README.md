# Rutas óptimas en Gran Canaria

Proyecto D2: búsqueda de rutas óptimas sobre la red viaria real de Gran Canaria (OpenStreetMap + OSMnx).

Equipo: Sara, María y Karla.

## Pregunta de investigación

Más allá de comparar algoritmos, el proyecto intenta responder a esto:

> ¿Qué zonas de Gran Canaria (con Las Palmas de Gran Canaria como caso de estudio) quedan "aisladas" para una persona a pie o en bici por culpa de la pendiente, y cuánto esfuerzo extra supone la ruta más corta frente a la de menor esfuerzo?

La respuesta sale de combinar los algoritmos (Dijkstra, A*, búsqueda bidireccional y Bellman-Ford), un modelo de esfuerzo basado en la pendiente y un barrido de pesos distancia/esfuerzo para aproximar el frente de Pareto.

## Instalación

Crear un entorno virtual:

    python3 -m venv .venv

Activar el entorno en macOS o Linux:

    source .venv/bin/activate

En Windows (PowerShell):

    .venv\Scripts\Activate.ps1

Instalar las dependencias:

    python -m pip install -r requirements.txt

La primera vez que se carga el grafo se descarga de OpenStreetMap (tarda unos minutos) y se guarda en `data/`, que no se sube a GitHub.

## Interfaz común

Todos los algoritmos tienen la siguiente firma base:

    def nombre(G, source, target, weight="length") -> RouteResult

- `weight`: `"length"` (metros), `"travel_time"` (segundos) o `"effort"` (coste de esfuerzo por pendiente, definido en `src/criteria/elevation.py`).
- `RouteResult` (en `src/algorithms/common.py`) devuelve `path`, `cost` y `expanded`.
- `expanded`: número de nodos expandidos durante la búsqueda. En Bellman-Ford se contabilizan las relajaciones de aristas, por lo que esta métrica no es directamente comparable con la del resto.
- Para cargar el grafo: `from src.data.graph_loader import load_graph` y luego `load_graph("drive")`, `load_graph("walk")` o `load_graph("bike")`.
- A* admite adicionalmente una heurística previamente construida para evitar repetir el preprocesamiento en cada consulta.

## Fases

### Fase inicial (juntas)

- [x] Estructura del repositorio.
- [x] Base común: `graph_loader.py` y `common.py` (PR #1 integrado en `main`).
- [x] Contratos comunes: firma de los algoritmos, `RouteResult`, cálculo del coste y recuento de nodos expandidos.
- [ ] Verificar la limpieza definitiva de archivos duplicados, estructura de paquetes y dependencias.
- [x] Descargar y guardar en `data/` los grafos `drive`, `walk` y `bike` y documentar sus tamaños (en `DATA_SOURCES.md`).

### Fase de desarrollo (cada una en su rama)

Cada integrante desarrolla los módulos asignados, sus pruebas y su documentación mediante ramas individuales y pull requests.

### Fase final (juntas)

- Integración y validación de los métodos.
- Ejecución de los experimentos definitivos.
- Análisis y discusión de resultados.
- Conclusiones y trabajo futuro.
- Revisión de la memoria, del README y de las dependencias.
- Registro de las versiones de las librerías utilizadas.
- Preparación de la presentación.

El apartado de uso de IA no se deja para el final: se va anotando durante todo el proyecto y se recoge en la sección «Uso de la inteligencia artificial» de la memoria.

## Reparto

Cada integrante tiene asignado un bloque de código, tests, visualización y una parte de la memoria.

| | Sara | María | Karla |
|---|---|---|---|
| **Código** | Dijkstra, búsqueda bidireccional y Bellman-Ford | A* con heurísticas admisibles Zero, Haversine y ALT, benchmark de miles de consultas y aproximación del frente de Pareto distancia/esfuerzo | Elevación y pendiente, modelo de esfuerzo, preferencia de vías y pesos del grafo para bici y a pie |
| **Tests** | Arnés común en `tests/` que compara con NetworkX en pares aleatorios y tests de sus algoritmos | Tests de A*, admisibilidad de las heurísticas, benchmark y optimización multicriterio | Tests de pendiente y esfuerzo, incluyendo valores finitos y cumplimiento de las cotas inferiores |
| **Visualización** | Funciones comunes de Folium y mapas: rutas de cada algoritmo y comparativa de criterios (coche, bici y a pie; más corta, más rápida y de menor esfuerzo) | Gráficas del benchmark y del frente de Pareto mediante Matplotlib | Mapas y figuras de zonas aisladas por pendiente, reutilizando las funciones de Sara |
| **Archivos** | `dijkstra.py`, `bidirectional.py`, `bellman_ford.py`, `map_visualizer.py`, `networkx_baseline.py`, `tests/test_algorithms.py` | `astar.py`, `heuristics.py`, `benchmark.py`, `config.py`, `multicriteria/pareto.py`, `experiments/make_figures.py`, `tests/test_astar.py` | `criteria/elevation.py`, `criteria/road_preference.py`, `data/weights.py`, `experiments/analysis.py`, `DATA_SOURCES.md`, `tests/test_criteria.py` |
| **Extra (si hay tiempo)** | Isócronas: zona alcanzable desde un punto con Dijkstra con corte | Comparación de estrategias de selección y número de landmarks en ALT, incorporada al estudio experimental | Multimodal a pie + guagua (GTFS), solo si se confirma antes que hay datos descargables |
| **Memoria** | Resumen, introducción y motivación, descripción del problema, estado del arte general de caminos mínimos, formulación del camino mínimo como problema de optimización y algoritmos clásicos | Estado del arte de A* y heurísticas, formulación multicriterio, metodología experimental y resultados | Datos (OSM, elevación, licencias), estado del arte de elevación y esfuerzo, modelo de esfuerzo, análisis de zonas aisladas, discusión y conclusiones |
| **Revisa los PR de** | María | Karla | Sara |

**Juntas:** base común, sección de uso de IA de la memoria, `docs/memoria/referencias.md` (cada una las suyas, verificadas), presentación y revisión final de la memoria.

Las funciones de dibujo de `map_visualizer.py` (Sara) las reutiliza Karla para sus mapas, para no duplicar código.

## Organización del trabajo

- **NetworkX provisional:** María y Karla pueden utilizar NetworkX para desarrollar y probar sus partes de forma independiente. La función de `networkx_baseline.py` utiliza la interfaz común y devuelve un `RouteResult`.
- **NetworkX como referencia:** se utiliza para validar las implementaciones propias. Los algoritmos deben obtener el mismo coste óptimo, aunque pueden devolver caminos diferentes cuando existen varias soluciones óptimas.
- **Mismas condiciones:** todas las comparaciones de algoritmos se realizan sobre el mismo grafo, las mismas consultas y los mismos pesos. Las consultas se generan con semilla fija desde `config.py`.
- **Extras:** son opcionales y se abordan únicamente después de completar los requisitos principales.

## Acuerdos técnicos

- **Atributos de arista:** `length`, `travel_time`, `grade` y `effort`. Al recargar un GraphML hay que comprobar que los atributos propios vuelven como números y no como texto (`edge_dtypes` en `ox.load_graphml`).

- **Heurísticas admisibles:** A* utiliza las variantes Zero, Haversine y ALT (landmarks). La heurística Haversine se escala mediante una cota inferior calculada a partir de los pesos reales de las aristas del grafo. Esta estrategia permite trabajar con distancia, tiempo y esfuerzo sin asumir una constante específica del modelo. Las heurísticas se construyen una sola vez mediante `build_heuristic` y se reutilizan durante el benchmark. Deben reconstruirse si cambia la topología del grafo o sus pesos.

- **Heurística ALT:** utiliza distancias óptimas precalculadas desde y hacia un conjunto de landmarks, considerando el carácter dirigido del grafo. Se estudian dos estrategias de selección: aleatoria con semilla fija y farthest selection. La estrategia farthest selecciona sucesivamente los nodos más alejados del conjunto de landmarks ya elegidos, utilizando la media de las distancias de ida y vuelta como medida de separación.

- **Variantes experimentales de A*:** Zero, Haversine, ALT con cuatro landmarks aleatorios, ALT con cuatro landmarks lejanos y ALT con ocho landmarks lejanos. La heurística Chord se descarta de la comparación definitiva por ofrecer resultados prácticamente idénticos a Haversine a la escala geográfica estudiada.

- **Preprocesamiento:** las distancias de ALT se precalculan mediante NetworkX. La búsqueda A* se realiza mediante una implementación propia. Los tiempos de preprocesamiento se registran por separado de los tiempos de consulta para analizar su coste y amortización.

- **Optimización multicriterio:** se utiliza una suma ponderada de distancia y esfuerzo, ambos expresados en metros o metros equivalentes en llano. Alfa=0 representa la minimización exclusiva de la distancia y alfa=1 la minimización exclusiva del esfuerzo. La suma ponderada permite aproximar el frente de Pareto, pero no garantiza recuperar todas las soluciones no dominadas, especialmente las soluciones eficientes no soportadas. Un barrido finito de alfa también puede omitir soluciones soportadas.

- **Alcance:** se utiliza la red `drive` de Gran Canaria para el benchmark. Bellman-Ford, debido a su complejidad O(V·E), se prueba en un subgrafo o con un número reducido de consultas. Para el esfuerzo a pie y en bici se puede utilizar Las Palmas de Gran Canaria como caso de estudio si el cálculo sobre la isla completa resulta demasiado costoso.

- **Métricas experimentales:** coste de la ruta, corrección respecto a NetworkX, tiempo de consulta, número de nodos expandidos y tiempo de preprocesamiento. Las relajaciones de Bellman-Ford se analizan de forma separada.

- **Reproducibilidad:** semillas fijas en `config.py`, consultas comunes para todos los métodos, scripts que regeneran las tablas y figuras, documentación de las fuentes de datos y registro final de las versiones de las librerías.

## Cómo trabajamos

- Cada una en su rama (`dijkstra`, `astar`, `elevacion`…). Nada va directo a `main`.
- Commits pequeños e incrementales siguiendo Conventional Commits (`feat:`, `fix:`, `test:`, `docs:`, `chore:`), con los mensajes en inglés británico.
- Ningún PR se mergea sin las pruebas correspondientes y la validación frente a NetworkX cuando proceda.
- Cada PR lo revisa la persona asignada antes de hacer merge. Las revisiones adicionales entre integrantes están permitidas.
- Si alguien necesita cambiar la interfaz común (`common.py`), se avisa a las otras dos antes.
- Cada una anota qué le pidió a la IA, cómo verificó los resultados y qué errores encontró a medida que trabaja, para la sección de uso de IA de la memoria.

## Ejecución de los tests

Desde la raíz del repositorio y con el entorno virtual activado:

    python -m pytest -v

Para ejecutar únicamente los tests de A*:

    python -m pytest tests/test_astar.py -v

## Benchmark de A*

Ejemplo de ejecución preliminar sobre la red de carreteras, optimizando la distancia:

    python -m src.experiments.benchmark --network drive --weight length --queries 200 --repeats 3

Para optimizar el tiempo de viaje:

    python -m src.experiments.benchmark --network drive --weight travel_time --queries 200 --repeats 3

Generación de las gráficas:

    python -m src.experiments.make_figures results/benchmark_drive_length.csv

Los experimentos con esfuerzo requieren un grafo peatonal o ciclista previamente enriquecido con los atributos de elevación, pendiente y esfuerzo.

Los resultados se almacenan en `results/`. Las ejecuciones preliminares permiten comprobar la corrección y el rendimiento antes de realizar los experimentos definitivos de mayor tamaño.
## Pendiente, esfuerzo y zonas aisladas

Requiere el modelo de elevación en `data/` (ver `DATA_SOURCES.md`). La primera vez se prepara el grafo con elevación, pendiente y esfuerzo (tarda unos minutos y se guarda en `data/gran_canaria_{walk,bike}_effort.graphml`):

    python -m src.data.weights --mode walk --dem data/GLO30_N27_00_W016_00.tif data/GLO30_N28_00_W016_00.tif
    python -m src.data.weights --mode bike --dem data/GLO30_N27_00_W016_00.tif data/GLO30_N28_00_W016_00.tif

Índice de aislamiento y comparación de rutas (más corta frente a menor esfuerzo):

    python -m src.experiments.analysis --mode walk --radii 500 1000 1500 3000
    python -m src.experiments.analysis --mode walk --zone laspalmas
    python -m src.experiments.analysis --mode bike

Opciones útiles: `--seeds 42 43 44` repite con varias semillas y resume la variación; `--algo dijkstra` usa nuestros algoritmos (isócronas y Dijkstra) en lugar de NetworkX.

Sensibilidad a los supuestos propios (modelo de bici y penalizaciones por tipo de vía), con los mismos orígenes y pares en todos los escenarios:

    python -m src.experiments.sensitivity --mode bike --study bici
    python -m src.experiments.sensitivity --mode walk --study vias
    python -m src.experiments.sensitivity --mode bike --study vias

## Mapas interactivos

    python -m src.experiments.make_maps
    python -m src.experiments.make_maps --only algoritmos isocronas

Genera en `results/maps/` (se abren con el navegador): la misma ruta con cada algoritmo, más corta frente a más rápida en coche, la misma consulta en coche, a pie y en bici, e isócronas a 5, 10, 15 y 20 min. Si existe el grafo con esfuerzo, también más corta frente a menor esfuerzo a pie y en bici. Las funciones de dibujo están en `src/visualization/map_visualizer.py`; para mapas con datos derivados del MDT hay que pasar `attribution=COPERNICUS_ATTRIBUTION`.

Mapas de zonas aisladas (orígenes coloreados por el índice de aislamiento, zonas de ~1 km y los 5 pares con más diferencia entre la ruta más corta y la de menor esfuerzo), a partir de los resultados de `src.experiments.analysis`:

    python -m src.experiments.make_maps --only aislamiento
    python -m src.visualization.isolation_map --mode walk --zone laspalmas --seed 42 --routes 10