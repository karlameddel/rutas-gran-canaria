# Referencias

Solo entran referencias reales y consultadas, con la referencia completa comprobada en una fuente fiable (editorial, repositorio institucional o DOI). Cada integrante añade las de su parte.

## Algoritmos de caminos mínimos (Sara y María)

### Algoritmos clásicos y mapas (Sara)

- **Dijkstra, E. W. (1959).** A note on two problems in connexion with graphs. *Numerische Mathematik*, 1(1), 269–271. https://doi.org/10.1007/BF01386390
  - Uso: algoritmo de Dijkstra (`src/algorithms/dijkstra.py`) y Dijkstra con corte para las isócronas y el índice de aislamiento (`src/algorithms/isochrones.py`).

- **Ford, L. R., Jr. (1956).** *Network Flow Theory* (Paper P-923). RAND Corporation, Santa Monica, CA. Copia en DTIC: https://apps.dtic.mil/sti/pdfs/AD0422842.pdf
  - Uso: origen del algoritmo de Bellman-Ford (`src/algorithms/bellman_ford.py`).

- **Bellman, R. (1958).** On a routing problem. *Quarterly of Applied Mathematics*, 16(1), 87–90. https://doi.org/10.1090/qam/102435
  - Uso: ecuaciones de optimalidad de Bellman y algoritmo de Bellman-Ford.

- **Moore, E. F. (1959).** The shortest path through a maze. En *Proceedings of the International Symposium on the Theory of Switching, Part II* (pp. 285–292). Harvard University Press, Cambridge, MA.
  - Uso: tercera fuente de Bellman-Ford-Moore y variante con cola (SPFA), que se menciona pero no se implementa.

- **Pohl, I. (1971).** Bi-directional search. En B. Meltzer y D. Michie (Eds.), *Machine Intelligence 6* (pp. 127–140). Edinburgh University Press, Edimburgo. https://aitopics.org/doc/classics:49B0B811
  - Uso: búsqueda bidireccional (`src/algorithms/bidirectional.py`).

- **Fredman, M. L. y Tarjan, R. E. (1987).** Fibonacci heaps and their uses in improved network optimization algorithms. *Journal of the ACM*, 34(3), 596–615. https://doi.org/10.1145/28869.28874
  - Uso: coste de Dijkstra con montículos de Fibonacci, en el estado del arte.

- **Cormen, T. H., Leiserson, C. E., Rivest, R. L. y Stein, C. (2009).** *Introduction to Algorithms* (3.ª ed.). MIT Press, Cambridge, MA. ISBN 978-0-262-03384-8.
  - Uso: complejidad de Bellman-Ford y detección de ciclos negativos.

- **Ahuja, R. K., Magnanti, T. L. y Orlin, J. B. (1993).** *Network Flows: Theory, Algorithms, and Applications*. Prentice Hall, Englewood Cliffs, NJ. ISBN 0-13-617549-X.
  - Uso: clasificación en algoritmos de etiquetado permanente y de corrección de etiquetas, formulación como flujo de coste mínimo y unimodularidad total.

- **Schrijver, A. (2012).** On the history of the shortest path problem. *Documenta Mathematica*, Extra Volume: Optimization Stories, 155–167. https://doi.org/10.4171/DMS/6/19
  - Uso: historia del problema en el estado del arte.

- **Bast, H., Delling, D., Goldberg, A. V., Müller-Hannemann, M., Pajor, T., Sanders, P., Wagner, D. y Werneck, R. F. (2016).** Route Planning in Transportation Networks. En L. Kliemann y P. Sanders (Eds.), *Algorithm Engineering: Selected Results and Surveys* (LNCS 9220, pp. 19–80). Springer, Cham. https://doi.org/10.1007/978-3-319-49487-6_2
  - Uso: técnicas de aceleración en redes de carreteras y criterio de parada de la búsqueda bidireccional.

- **Hagberg, A. A., Schult, D. A. y Swart, P. J. (2008).** Exploring Network Structure, Dynamics, and Function using NetworkX. En G. Varoquaux, T. Vaught y J. Millman (Eds.), *Proceedings of the 7th Python in Science Conference (SciPy 2008)* (pp. 11–15). Pasadena, CA. https://proceedings.scipy.org/articles/TCWV9851
  - Uso: implementaciones de referencia para validar nuestros algoritmos (`src/algorithms/networkx_baseline.py` y `tests/`).

- **folium** (Python Visualization). folium: Python Data, Leaflet.js Maps, versión 1.0.0. https://python-visualization.github.io/folium/ (consultado el 04/12/2026).
  - Uso: mapas interactivos de rutas, isócronas y aislamiento (`src/visualization/`).

### A* y optimización multicriterio (María)

- **Hart, P. E., Nilsson, N. J. y Raphael, B. (1968).** A Formal Basis for the Heuristic Determination of Minimum Cost Paths. *IEEE Transactions on Systems Science and Cybernetics*, 4(2), 100–107. https://doi.org/10.1109/TSSC.1968.300136
  - Uso: fundamento teórico del algoritmo A*, función de evaluación, admisibilidad y consistencia de las heurísticas (`src/algorithms/astar.py` y `src/algorithms/heuristics.py`).

- **Goldberg, A. V. y Harrelson, C. (2005).** Computing the Shortest Path: A* Search Meets Graph Theory. En *Proceedings of the Sixteenth Annual ACM-SIAM Symposium on Discrete Algorithms (SODA)* (pp. 156–165). https://www.microsoft.com/en-us/research/publication/computing-the-shortest-path-a-search-meets-graph-theory-2/
  - Uso: heurística ALT basada en landmarks y la desigualdad triangular, preprocesamiento de distancias en grafos dirigidos y estrategias de selección de landmarks (`src/algorithms/heuristics.py`). También sirve de fundamento para la comparación experimental entre selección aleatoria y farthest selection (`src/experiments/benchmark.py`).

- **Ehrgott, M. (2005).** *Multicriteria Optimization* (2.ª ed.). Springer, Berlin, Heidelberg. https://doi.org/10.1007/3-540-27659-9
  - Uso: formulación del problema de optimización multicriterio distancia/esfuerzo, dominancia de Pareto, soluciones eficientes y método de suma ponderada. Fundamenta las limitaciones de la aproximación del frente de Pareto mediante un barrido finito de pesos (`src/multicriteria/pareto.py`).

## Elevación, esfuerzo y datos (Karla)

- **Minetti, A. E., Moia, C., Roi, G. S., Susta, D. y Ferretti, G. (2002).** Energy cost of walking and running at extreme uphill and downhill slopes. *Journal of Applied Physiology*, 93(3), 1039–1046. https://doi.org/10.1152/japplphysiol.01177.2001
  - Uso: polinomio del coste energético de caminar en función de la pendiente, medido entre −0,45 y +0,45 en cinta. Es nuestro modelo de esfuerzo a pie (`src/criteria/elevation.py`), normalizado por el coste en llano.

- **Boeing, G. (2017).** OSMnx: New methods for acquiring, constructing, analyzing, and visualizing complex street networks. *Computers, Environment and Urban Systems*, 65, 126–139. https://doi.org/10.1016/j.compenvurbsys.2017.05.004
  - Uso: descarga y construcción de las redes `drive`, `walk` y `bike` de Gran Canaria y del límite del municipio de Las Palmas.

- **Copernicus DEM GLO-30** (Copernicus Digital Elevation Model, 30 m). Programa Copernicus de la Unión Europea y la ESA; datos producidos por Airbus Defence and Space GmbH a partir de la misión TanDEM-X. Edición de 2021, accedida el 30/11/2026 desde https://registry.opendata.aws/copernicus-dem
  - Licencia: *Licence for the use of the Copernicus WorldDEM-30*, https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/DEM/resources/license/License-COPDEM-30.pdf
  - Atribución obligatoria (datos adaptados): "produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved".
  - Documentación técnica: Airbus Defence and Space (2022). *Copernicus DEM Product Handbook*, versión 5.0.

- **OpenStreetMap.** © OpenStreetMap contributors, datos disponibles bajo la Open Database License (ODbL). https://www.openstreetmap.org/copyright. Red viaria descargada el 30/11/2026; límite del municipio de Las Palmas, el 01/12/2026.
