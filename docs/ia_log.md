# Uso de la inteligencia artificial

Registro obligatorio del uso de herramientas de IA en el proyecto. Cada integrante documenta su parte: herramientas, tareas, ejemplos de peticiones, valoración crítica y errores detectados. Este registro es la base de la sección "Uso de la inteligencia artificial" de la memoria.

## Sara

_Pendiente._

## María

_Pendiente._

## Karla (elevación, esfuerzo y zonas aisladas)

### Herramientas

- Claude (Anthropic), en la aplicación de claude.ai, con acceso de lectura al repositorio, ejecución de código en un entorno aislado y búsqueda web. `[Completar con el modelo que aparezca en la aplicación]`

### Para qué se usó

- Elegir el proyecto dentro del catálogo y repartir el trabajo entre las tres.
- Diseñar e implementar el bloque de elevación y esfuerzo (`src/criteria/elevation.py`, `road_preference.py`, `src/data/weights.py`), el análisis de zonas aisladas (`src/experiments/analysis.py`) y el análisis de sensibilidad (`src/experiments/sensitivity.py`), con sus tests.
- Revisar las pull requests de Sara y María: lectura del código, ejecución de los tests y pruebas adicionales comparando con NetworkX en miles de consultas aleatorias.
- Interpretar los resultados de las ejecuciones reales y proponer comprobaciones de robustez (semillas, radio, filtro de orígenes, parámetros del modelo).
- Instrucciones de git, PowerShell y entorno virtual; borrador de la memoria en LaTeX; búsqueda y verificación de referencias.

Todas las ejecuciones con datos reales (grafos de la isla y MDT) se hicieron en mi ordenador: la IA no tenía acceso a esos datos y trabajaba con grafos sintéticos de prueba.

### Ejemplos de peticiones

1. "Ayúdame a hacer mi parte": diseño del modelo de esfuerzo (Minetti a pie, modelo propio en bici), de la cota inferior para A* y del índice de aislamiento.
2. "María me puso esto en mi PR: […]": corregir los puntos de una revisión (comprobar todos los nodos al recargar el graphml, cota exacta del factor mínimo).
3. "Sara me comentó esto, vamos a mejorarlo: […]": cambiar el suavizado de la elevación y medir el aislamiento a la ida y a la vuelta.
4. "Elige lo que creas más conveniente y ayúdame a hacerlo": elección y descarga del modelo de elevación (Copernicus GLO-30 frente al MDT05).
5. "Haz el código pertinente": análisis de sensibilidad del modelo de bici y de las penalizaciones, y varias semillas.

### Valoración crítica

- **Útil** para escribir código con tests desde el principio, para revisar PR con pruebas que no habríamos hecho a mano (miles de consultas aleatorias con casos límite) y para interpretar resultados y proponer comprobaciones.
- **Limitaciones**: no podía ejecutar nada con los datos reales, así que varios fallos solo aparecieron al ejecutarlo en mi ordenador. Varias decisiones de método que proponía eran discutibles y las detectaron las revisiones de mis compañeras, no la IA. Sus predicciones sobre los resultados no siempre se cumplieron. Todo lo que propone hay que comprobarlo ejecutándolo.
- Las decisiones finales (fuente de elevación, índice de ida y vuelta, polígono del municipio, qué resultados van a la memoria) las tomamos nosotras después de verlas con datos reales.

### Errores detectados

| Error de la IA | Cómo se detectó | Corrección |
|---|---|---|
| El suavizado de la elevación promediaba con todos los vecinos sin mirar la distancia: podía invertir pendientes (con datos reales, el 18,8 % de las aristas a pie). | Revisión de Sara | Suavizar solo con vecinos a ≤ 30 m (4,9 % de pendientes invertidas) |
| El índice de aislamiento medía solo la salida del origen: las zonas altas parecían muy accesibles porque bajar cuesta menos. | Revisión de Sara | Índice de ida y vuelta |
| Los pares de la comparación de rutas se sorteaban en toda la isla (mediana de 21,5 km en línea recta). La conclusión ("solo un 1,8 % de esfuerzo extra") no era válida a pie. | Al analizar los resultados reales | Pares a distancia de peatón (500 m–3 km) |
| El caso de estudio de Las Palmas usaba un rectángulo aproximado que dejaba fuera el 25 % de los nodos del municipio. | Revisión de Sara | Polígono del municipio de OSM |
| `analysis.py` importaba `SEED` de `src/config.py`, que aún estaba vacío en `main` (la IA lo había probado con la PR de María ya unida). | Error al ejecutar `pytest` en mi ordenador | Valor por defecto hasta que se fundió la PR |
| Una definición de "pendiente invertida" contaba como inversión pasar a llano. | Tests | Contar solo cambios a signo opuesto |
| Predijo que, con un filtro de orígenes menos estricto, el aislamiento de las zonas altas subiría; bajó ligeramente. | Ejecución con `--min-reach 5` | Se explica como limitación del índice (no mide la escasez de red) |
| Propuso un servidor alternativo de Overpass que tampoco respondió. | Ejecución | Copiar los grafos ya descargados por Sara |
| Las referencias de Minetti (2002) y Boeing (2017) se escribieron de memoria. | Marcadas como pendientes de verificar | Verificadas con DOI antes de citarlas |
| Los parámetros del modelo de bici y las penalizaciones por tipo de vía son inventados (sin fuente). | Señalado desde el principio | Análisis de sensibilidad: la conclusión se mantiene, la magnitud no |
| Los nombres de barrio de las zonas más aisladas de Las Palmas se dedujeron de las coordenadas. | Pendiente | Comprobar en un mapa antes de nombrarlos en la memoria |
