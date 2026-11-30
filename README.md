# Rutas óptimas en Gran Canaria

Proyecto D2: búsqueda de rutas óptimas sobre la red viaria real de Gran Canaria (OpenStreetMap + OSMnx).

Equipo: Sara, María y Karla.

## Pregunta de investigación

Más allá de comparar algoritmos, el proyecto intenta responder a esto:

> ¿Qué zonas de Gran Canaria (con Las Palmas de Gran Canaria como caso de estudio) quedan "aisladas" para una persona a pie o en bici por culpa de la pendiente, y cuánto esfuerzo extra supone la ruta más corta frente a la de menor esfuerzo?

La respuesta sale de combinar los algoritmos (Dijkstra, A*, bidireccional, Bellman-Ford), un modelo de esfuerzo basado en la pendiente y un barrido de pesos distancia/esfuerzo (frente de Pareto).

## Instalación

    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt

La primera vez que se carga el grafo se descarga de OpenStreetMap (tarda unos minutos) y se guarda en `data/`, que no se sube a GitHub.

## Interfaz común

Todos los algoritmos tienen esta firma:

    def nombre(G, source, target, weight="length") -> RouteResult

- `weight`: `"length"` (metros), `"travel_time"` (segundos) o `"effort"` (coste de esfuerzo por pendiente, definido en `src/criteria/elevation.py`).
- `RouteResult` (en `src/algorithms/common.py`) devuelve `path`, `cost` y `expanded`.
- `expanded` = nº de nodos sacados de la cola de prioridad. En Bellman-Ford, nº de relajaciones de aristas (no es comparable con el del resto).
- Para cargar el grafo: `from src.data.graph_loader import load_graph` y luego `load_graph("drive")`, `load_graph("walk")` o `load_graph("bike")`.

## Fases

### Fase inicial (juntas)

- [x] Estructura del repositorio.
- [x] Base común: `graph_loader.py` y `common.py` (PR #1 ya integrado en `main`).
- [x] Contratos comunes: firma de los algoritmos, `RouteResult`, cálculo del coste y recuento de nodos expandidos.
- [ ] Limpieza: borrar `src/effort/` (duplica `src/criteria/elevation.py`), mover `experiments/make_figures.py` a `src/experiments/`, añadir `__init__.py` en `src/multicriteria/` y `pytest` a `requirements.txt`.
- [ ] Descargar y guardar en `data/` los grafos `drive`, `walk` y `bike` y comprobar su tamaño (`len(G)`).
- [ ] PR con la limpieza a `main` antes de abrir las ramas individuales.

### Fase de desarrollo (cada una en su rama)

Ver el reparto de abajo. Una vez integrada la limpieza en `main`, cada una trabaja en su propia rama.

### Fase final (juntas)

- Integración y validación de los métodos.
- Análisis y discusión de resultados.
- Conclusiones y trabajo futuro.
- Revisión de la memoria, del README y de las dependencias (versiones fijadas con `pip freeze`).
- Preparación de la presentación.

El apartado de uso de IA no se deja para el final: se va rellenando en `docs/ia_log.md` durante todo el proyecto.

## Reparto

Cada una tiene la misma carga: un bloque de código obligatorio, tests, visualización, un extra opcional y una parte de la memoria.

| | Sara | María | Karla |
|---|---|---|---|
| **Código** | Dijkstra, búsqueda bidireccional y Bellman-Ford | A* con 2–3 heurísticas admisibles, benchmark de miles de consultas (nodos expandidos, tiempo y coste) y frente de Pareto distancia/esfuerzo | Elevación y pendiente, modelo de esfuerzo, preferencia de vías y pesos del grafo para bici y a pie |
| **Tests** | Arnés común en `tests/` que compara con `networkx` en cientos de pares aleatorios (lo primero que sube) y tests de sus algoritmos | Tests de A* y de la admisibilidad de las heurísticas | Tests de pendiente y esfuerzo (sin NaN, esfuerzo nunca por debajo de la cota acordada) |
| **Visualización** | Funciones comunes de folium y mapas: rutas de cada algoritmo y comparativa de criterios (coche, bici y a pie; más corta, más rápida y de menor esfuerzo) | Gráficas del benchmark y del frente de Pareto (matplotlib) | Mapa y figuras de zonas aisladas por pendiente (reutiliza las funciones de Sara) |
| **Archivos** | `dijkstra.py`, `bidirectional.py`, `bellman_ford.py`, `map_visualizer.py`, `networkx_baseline.py`, `tests/test_algorithms.py` | `astar.py`, `heuristics.py`, `benchmark.py`, `config.py`, `multicriteria/pareto.py`, `experiments/make_figures.py` | `criteria/elevation.py`, `criteria/road_preference.py`, `data/weights.py`, `experiments/analysis.py`, `DATA_SOURCES.md` |
| **Extra (si hay tiempo)** | Isócronas: zona alcanzable desde un punto con Dijkstra con corte | Heurística ALT (landmarks) para A* | Multimodal a pie + guagua (GTFS), solo si se confirma antes que hay datos descargables |
| **Memoria** | Resumen, introducción y motivación, descripción del problema, estado del arte general de caminos mínimos, formulación del camino mínimo como problema de optimización y algoritmos clásicos | Estado del arte de A* y heurísticas, formulación multicriterio, metodología experimental y resultados | Datos (OSM, elevación, licencias), estado del arte de elevación y esfuerzo, modelo de esfuerzo, análisis de zonas aisladas, discusión y conclusiones |
| **Revisa los PR de** | María | Karla | Sara |

**Juntas:** base común, `docs/ia_log.md` (cada una su sección, se actualiza en cada PR), `docs/memoria/referencias.md` (cada una las suyas, verificadas), presentación y revisión final de la memoria.

Las funciones de dibujo de `map_visualizer.py` (Sara) las reutiliza Karla para sus mapas, para no duplicar código.

## Organización del trabajo

- **NetworkX provisional:** María y Karla pueden usar NetworkX para desarrollar y probar sus partes sin esperar a los algoritmos de Sara. Para que el cambio sea trivial, Sara sube `networkx_baseline.py`: una función con la misma firma que los demás algoritmos que devuelve un `RouteResult` calculado con NetworkX. Cambiarla por el algoritmo propio es una sola línea.
- **NetworkX como referencia:** también se usa para validar las implementaciones propias (mismos caminos y costes en cientos de pares aleatorios).
- **Mismas condiciones:** todas las comparaciones de algoritmos se hacen sobre el mismo grafo, las mismas consultas y los mismos pesos. Las consultas se generan con semilla fija desde `config.py`.
- **Extras:** son opcionales y se abordan únicamente después de completar los requisitos principales.

## Acuerdos técnicos

- **Atributos de arista:** `length`, `travel_time`, `grade` y `effort`. Al recargar un graphml hay que comprobar que los atributos propios vuelven como números y no como texto (`edge_dtypes` en `ox.load_graphml`).
- **Heurísticas admisibles:** Karla documenta en `criteria/elevation.py` una constante `EFFORT_MIN_FACTOR` (cota inferior de `effort / length` en cualquier arista). María escala la heurística con ella para que A* siga siendo correcto con `weight="effort"`.
- **Alcance:** la red `drive` de la isla entera para el benchmark. Bellman-Ford (O(V·E)) se prueba en un subgrafo o con pocas consultas. Para el esfuerzo a pie y en bici se puede usar Las Palmas como caso de estudio ampliado si el cálculo sobre la isla es pesado.
- **Reproducibilidad:** semillas fijas en `config.py`, scripts que regeneran todas las tablas y figuras, y versiones de librerías fijadas al final con `pip freeze`.

## Cómo trabajamos

- Cada una en su rama (`dijkstra`, `astar`, `elevacion`…). Nada va directo a `main`.
- Commits pequeños e incrementales siguiendo Conventional Commits (`feat:`, `fix:`, `test:`, `docs:`, `chore:`), con los mensajes en inglés británico.
- Ningún PR se mergea sin tests que comparen con `networkx` (o, en el caso de esfuerzo, sin sus tests propios).
- Cada PR lo revisa la persona indicada en la tabla antes de hacer merge.
- Si alguien necesita cambiar la interfaz común (`common.py`), se avisa a las otras dos antes.
- Cada una anota en `docs/ia_log.md` qué le pidió a la IA y qué errores encontró, a medida que trabaja.ç

- **Heurísticas admisibles:** A* utiliza las variantes Zero, Haversine y ALT (landmarks). La heurística Haversine se escala mediante una cota inferior calculada a partir de los pesos reales de las aristas del grafo. Esta estrategia permite trabajar con distancia, tiempo y esfuerzo sin asumir una constante específica del modelo. Las heurísticas se construyen una sola vez mediante `build_heuristic` y se reutilizan durante el benchmark. Deben reconstruirse si cambia el grafo o sus pesos. ALT utiliza cuatro landmarks seleccionados con semilla fija y distancias precalculadas en ambos sentidos.

- **Optimización multicriterio:** se utiliza la convención alfa=0 para minimizar distancia y alfa=1 para minimizar esfuerzo. El barrido mediante suma ponderada proporciona una aproximación del frente de Pareto, ya que no garantiza encontrar todas las soluciones no dominadas.