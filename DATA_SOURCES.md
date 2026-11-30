# Fuentes de datos

Documento obligatorio: origen y licencia de todos los datos. Los campos marcados con `[RELLENAR]` o `[VERIFICAR]` siguen pendientes.

Los datos no se suben al repositorio (`data/` está fuera de git): aquí está cómo obtenerlos.

## 1. Red viaria: OpenStreetMap

| Campo | Valor |
|---|---|
| Fuente | OpenStreetMap, obtenida con OSMnx (`graph_from_place("Gran Canaria, Spain")`) a través de la Overpass API |
| Licencia | ODbL. Atribución: © OpenStreetMap contributors (https://www.openstreetmap.org/copyright) |
| Redes usadas | `drive`, `walk`, `bike` |
| Fecha de descarga | `[RELLENAR]` (OSM cambia a diario: guardad la fecha para reproducir resultados) |
| Tamaño del grafo | `[RELLENAR]` nodos / aristas por red |

Cómo obtenerla: `load_graph(network_type)` (en `src/data/graph_loader.py`) la descarga la primera vez y la guarda en `data/gran_canaria_{red}.graphml`.

Nota: el servidor público de Overpass (`overpass-api.de`) puede rechazar la consulta de la isla entera cuando está saturado (error 502). En ese caso hay que reintentar más tarde o copiar los `.graphml` de otra integrante del grupo.

Prueba preliminar (30/11/2026): centro de Las Palmas de Gran Canaria, 1,5 km alrededor de (28.1235, −15.4363), red `walk`: 2.531 nodos y 7.354 aristas.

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
| Referencia vertical | `[VERIFICAR]` (según la documentación del producto, EGM2008) |
| Valor nodata | No definido en el fichero (`None`). El código descarta igualmente las elevaciones fuera de [−100, 3000] m |
| Licencia | Términos de la licencia Copernicus para GLO-30 Public: uso libre para el público general. `[RELLENAR: resumen y enlace exacto a los términos]` |
| Fecha de descarga | 30/11/2026 |
| Versión | `[VERIFICAR]` (la del bucket en la fecha de descarga) |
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

Efecto del suavizado en la prueba preliminar (7.354 aristas):

| | Sin suavizar | Suavizado local (30 m) | Todos los vecinos |
|---|---|---|---|
| Aristas con pendiente > 10 % | 25,1 % | 19,9 % | 19,7 % |
| Aristas en el tope del 30 % | 4,9 % | 1,7 % | 4,1 % |
| Pendientes con signo invertido | — | 7,7 % | 23,1 % |

### Alternativa no usada: MDT05 (CNIG/IGN)

| Campo | Valor |
|---|---|
| Tipo | Modelo digital del **terreno** (sin edificios ni vegetación) |
| Resolución | 5 m |
| Licencia | CC BY 4.0 según su ficha en datos.gob.es |
| Descarga | Centro de Descargas del CNIG (centrodedescargas.cnig.es), por hojas |
| Cobertura de Canarias | `[COMPROBAR]`: la ficha de datos.gob.es no la confirma explícitamente |

## 3. Modelos y software (no son datos, pero van a las referencias)

- Modelo de esfuerzo a pie: Minetti et al. (2002), coste energético de caminar y correr en pendiente (J. Appl. Physiol.). `[VERIFICAR la referencia completa antes de citarla]`
- OSMnx: Boeing, G. (2017), OSMnx: new methods for acquiring, constructing, analyzing, and visualizing complex street networks (Computers, Environment and Urban Systems). `[VERIFICAR la referencia completa antes de citarla]`
- El modelo de esfuerzo en bici y las penalizaciones por tipo de vía son supuestos propios: justificarlos y hacer un análisis de sensibilidad.