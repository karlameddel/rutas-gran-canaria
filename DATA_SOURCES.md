# Fuentes de datos

Documento obligatorio: origen y licencia de todos los datos.

Los datos no se suben al repositorio (`data/` está fuera de git): aquí está cómo obtenerlos.

## 1. Red viaria: OpenStreetMap

| Campo | Valor |
|---|---|
| Fuente | OpenStreetMap, obtenida con OSMnx (`graph_from_place("Gran Canaria, Spain")`) a través de la Overpass API |
| Licencia | ODbL. Atribución: © OpenStreetMap contributors (https://www.openstreetmap.org/copyright) |
| Redes usadas | `drive`, `walk`, `bike` |
| Fecha de descarga | 30/11/2026 (`drive` 11:54, `walk` 19:48, `bike` 19:58) |
| Versión de OSMnx | 2.2.0 |
| Tamaño del grafo | `drive`: 23.249 nodos / 46.762 aristas; `walk`: 72.010 nodos / 192.424 aristas; `bike`: 60.303 nodos / 134.056 aristas |

Cómo obtenerla: `load_graph(network_type)` (en `src/data/graph_loader.py`) la descarga la primera vez y la guarda en `data/gran_canaria_{red}.graphml`.

Nota: el servidor público de Overpass (`overpass-api.de`) puede rechazar la consulta de la isla entera cuando está saturado (error 502). En ese caso hay que reintentar más tarde o copiar los `.graphml` de otra integrante del grupo.

Prueba preliminar (30/11/2026): centro de Las Palmas de Gran Canaria, 1,5 km alrededor de (28.1235, −15.4363), red `walk`: 2.531 nodos y 7.354 aristas.

### Zona de estudio: municipio de Las Palmas de Gran Canaria

| Campo | Valor |
|---|---|
| Fuente | Límite administrativo de OpenStreetMap, con `ox.geocode_to_gdf("Las Palmas de Gran Canaria, Spain")` (vía Nominatim) |
| Licencia | ODbL (© OpenStreetMap contributors) |
| Fichero local | `data/zona_laspalmas.geojson` (se crea la primera vez que se usa `--zone laspalmas`; después siempre se lee de ahí) |
| Fecha de descarga | 01/12/2026 (primera ejecución con `--zone laspalmas`) |

Se usa el polígono del municipio y no un rectángulo: el rectángulo aproximado que usamos al principio dejaba fuera el 25 % de los nodos del municipio en la red `walk` (3.708 de 14.779), sobre todo Tamaraceite (oeste) y Marzagán (sur), que son las zonas altas.

## 2. Elevación (modelo digital de elevación)

Se usa para calcular la pendiente de cada arista.

**Decisión: Copernicus DEM GLO-30.** Son solo dos teselas, se descargan sin cuenta y cubren la isla entera, así que nos permite tener el flujo completo funcionando ya. Su principal inconveniente es que es un modelo de **superficie** (incluye edificios y vegetación) a 30 m, lo que mete ruido en las pendientes de calle. Queda como trabajo futuro, y como análisis de sensibilidad, repetir el cálculo con el MDT05 del CNIG (modelo de terreno, 5 m).

| Campo | Valor |
|---|---|
| Producto | Copernicus DEM GLO-30 Public (Copernicus Digital Elevation Model) |
| Tipo | Modelo digital de **superficie** (DSM): incluye edificios y vegetación |
| Resolución | 1 segundo de arco (~30 m) |
| Formato | GeoTIFF optimizado para la nube (COG), teselas de 1° × 1° |
| Sistema de referencia | EPSG:4326 (comprobado con rasterio) |
| Referencia vertical | Alturas ortométricas sobre el geoide EGM2008 (EPSG:3855). Una altura 0 no equivale exactamente al nivel medio del mar; para pendientes da igual, porque solo cuentan las diferencias de altura |
| Valor nodata | No definido en el fichero (`None`). El código descarta igualmente las elevaciones fuera de [−100, 3000] m |
| Licencia | *Licence for the use of the Copernicus WorldDEM-30*: gratuita, mundial y perpetua; permite reproducir, distribuir, adaptar y combinar los datos, para uso comercial y no comercial. Texto: https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/DEM/resources/license/License-COPDEM-30.pdf |
| Atribución obligatoria | Como publicamos resultados derivados (pendientes, esfuerzo), la licencia (art. 6.b) pide esta nota: "produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved". Va también en la memoria, junto a la figura o en la sección de datos |
| Fecha de descarga | 30/11/2026 |
| Versión | Edición de 2021 del Copernicus DEM, según la ficha del bucket público de AWS. La versión de cada tesela (`tileVersion`) se puede leer en los metadatos del GeoTIFF |
| Cita sugerida | "Copernicus Digital Elevation Model (DEM) was accessed on 30/11/2026 from https://registry.opendata.aws/copernicus-dem" |

### Teselas usadas

| Tesela | Fichero local | Límites (lon, lat) |
|---|---|---|
| `Copernicus_DSM_COG_10_N27_00_W016_00_DEM` | `data/GLO30_N27_00_W016_00.tif` | −16 a −15, 27 a 28 |
| `Copernicus_DSM_COG_10_N28_00_W016_00_DEM` | `data/GLO30_N28_00_W016_00.tif` | −16 a −15, 28 a 29 |

Entre las dos cubren toda Gran Canaria (aprox. −15,85 a −15,35 de longitud y 27,73 a 28,18 de latitud).

### Cómo descargarlas (PowerShell, desde la raíz del repo)

```powershell
mkdir data -ErrorAction SilentlyContinue
$b = "https://copernicus-dem-30m.s3.amazonaws.com"
foreach ($t in "N27_00_W016_00","N28_00_W016_00") {
  Invoke-WebRequest "$b/Copernicus_DSM_COG_10_${t}_DEM/Copernicus_DSM_COG_10_${t}_DEM.tif" -OutFile "data\GLO30_$t.tif"
}
```

### Comprobaciones hechas

- CRS y límites leídos con rasterio: coinciden con las teselas esperadas.
- Elevación en dos puntos de referencia (coordenadas aproximadas):
  - Cerca del Pico de las Nieves (27.9628, −15.5702): 1.928 m. La cumbre real ronda los 1.950 m.
  - Santa Catalina, Las Palmas (28.1397, −15.4328): 21 m.

### Preprocesado aplicado (`src/criteria/elevation.py`)

1. Elevación de cada nodo: valor del píxel más cercano del MDT.
2. Se descartan los valores fuera de [−100, 3000] m y se rellenan los nodos sin dato con la media de sus vecinos.
3. Suavizado: cada nodo se promedia con sus vecinos a 30 m o menos (una iteración). La elevación sin suavizar se guarda en `elevation_raw`.
4. Pendiente de cada arista dirigida a partir de los dos extremos, recortada a ±30 %.

Efecto del suavizado sobre la isla entera (salida de `python -m src.data.weights`):

| | Sin suavizar | Suavizado local (30 m) | Todos los vecinos |
|---|---|---|---|
| **A pie** (192.424 aristas) | | | |
| Mediana de \|pendiente\| | 4,25 % | 3,86 % | 3,96 % |
| Percentil 90 | 17,8 % | 15,2 % | 21,5 % |
| Aristas con pendiente > 10 % | 24,6 % | 20,6 % | 23,8 % |
| Aristas en el tope del 30 % | 3,5 % | 1,8 % | 6,7 % |
| Pendientes con signo invertido | — | 4,9 % | 18,8 % |
| **En bici** (134.056 aristas) | | | |
| Mediana de \|pendiente\| | 4,75 % | 4,17 % | 4,09 % |
| Percentil 90 | 17,3 % | 15,3 % | 22,5 % |
| Aristas con pendiente > 10 % | 25,6 % | 21,9 % | 24,4 % |
| Aristas en el tope del 30 % | 2,7 % | 1,3 % | 7,2 % |
| Pendientes con signo invertido | — | 3,3 % | 18,3 % |

Promediar con todos los vecinos no solo invierte muchas más pendientes: además aumenta las pendientes extremas (más aristas en el tope). El suavizado local las reduce.

### Alternativa no usada: MDT05 (CNIG/IGN)

| Campo | Valor |
|---|---|
| Tipo | Modelo digital del **terreno** (sin edificios ni vegetación) |
| Resolución | 5 m |
| Licencia | CC BY 4.0 según su ficha en datos.gob.es |
| Descarga | Centro de Descargas del CNIG (centrodedescargas.cnig.es), por hojas |
| Cobertura de Canarias | No comprobada (no lo hemos usado) |

## 3. Modelos y software (no son datos, pero van a las referencias)

Referencias completas y verificadas en `docs/memoria/referencias.md`.

- Modelo de esfuerzo a pie: Minetti, A. E., Moia, C., Roi, G. S., Susta, D. y Ferretti, G. (2002). Energy cost of walking and running at extreme uphill and downhill slopes. *Journal of Applied Physiology*, 93(3), 1039–1046. doi:10.1152/japplphysiol.01177.2001
- OSMnx: Boeing, G. (2017). OSMnx: New methods for acquiring, constructing, analyzing, and visualizing complex street networks. *Computers, Environment and Urban Systems*, 65, 126–139. doi:10.1016/j.compenvurbsys.2017.05.004
- El modelo de esfuerzo en bici y las penalizaciones por tipo de vía son supuestos propios. Su efecto se mide con `python -m src.experiments.sensitivity` (resultados en la memoria).
