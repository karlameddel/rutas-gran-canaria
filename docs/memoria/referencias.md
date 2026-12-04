# Referencias

Solo entran referencias reales y consultadas, con la referencia completa comprobada en una fuente fiable (editorial, repositorio institucional o DOI). Cada integrante añade las de su parte.

## Algoritmos de caminos mínimos (Sara y María)

_Pendiente de completar._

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
