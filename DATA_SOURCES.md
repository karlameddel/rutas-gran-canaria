# Fuentes de datos

Documento obligatorio: origen y licencia de todos los datos. Los campos marcados con `[RELLENAR]` hay que completarlos con lo que realmente descarguéis (fecha, URL exacta, versión).

## 1. Red viaria: OpenStreetMap

| Campo | Valor |
|---|---|
| Fuente | OpenStreetMap, obtenida con OSMnx (`graph_from_place("Gran Canaria, Spain")`) |
| Licencia | ODbL. Atribución: © OpenStreetMap contributors (https://www.openstreetmap.org/copyright) |
| Redes usadas | `drive`, `walk`, `bike` |
| Fecha de descarga | `[RELLENAR]` (OSM cambia a diario: guardad la fecha para reproducir resultados) |
| Tamaño del grafo | `[RELLENAR]` nodos / aristas por red |

## 2. Elevación (modelo digital del terreno)

Se usa para calcular la pendiente de cada arista. Decisión: `[RELLENAR: cuál habéis elegido y por qué]`.

| | MDT05 (CNIG/IGN) | Copernicus DEM GLO-30 |
|---|---|---|
| Tipo | Modelo digital del **terreno** (sin edificios ni vegetación) | Modelo digital de **superficie** (incluye edificios y vegetación) |
| Resolución | 5 m | 30 m |
| Licencia | CC BY 4.0 según su ficha en datos.gob.es | Términos de la licencia Copernicus (leerlos y resumirlos aquí: `[RELLENAR]`) |
| Descarga | Centro de Descargas del CNIG (centrodedescargas.cnig.es); hay que bajar varias hojas y pasarlas todas a `--dem` | Bucket público de AWS `copernicus-dem-30m` (región `eu-central-1`), acceso anónimo sin cuenta |
| Cobertura de Canarias | `[COMPROBAR]`: la ficha de datos.gob.es no la confirma explícitamente | `[COMPROBAR]` |
| Sistema de referencia | `[COMPROBAR con rasterio]` (el código reproyecta solo si no es EPSG:4326) | `[COMPROBAR con rasterio]` |
| Cita sugerida | `[RELLENAR]` | El registro sugiere: "Copernicus Digital Elevation Model (DEM) was accessed on DATE from https://registry.opendata.aws/copernicus-dem" |

Recomendación: si el MDT05 cubre Gran Canaria, es mejor para peatones y ciclistas (terreno desnudo y 5 m de resolución). Un modelo de superficie a 30 m mete ruido en las calles (edificios y árboles se leen como "subidas").

Datos de la descarga: fecha `[RELLENAR]`, hojas o tiles usados `[RELLENAR]`, versión `[RELLENAR]`.

## 3. Modelos y software (no son datos, pero van a las referencias)

- Modelo de esfuerzo a pie: Minetti et al. (2002), coste energético de caminar y correr en pendiente (J. Appl. Physiol.). `[VERIFICAR la referencia completa antes de citarla]`
- OSMnx: Boeing, G. (2017), OSMnx: new methods for acquiring, constructing, analyzing, and visualizing complex street networks (Computers, Environment and Urban Systems). `[VERIFICAR la referencia completa antes de citarla]`
- El modelo de esfuerzo en bici y las penalizaciones por tipo de vía son supuestos propios: justificarlos y hacer un análisis de sensibilidad.
