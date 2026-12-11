---
title: Rutas óptimas en Gran Canaria
---

# Rutas óptimas en Gran Canaria

Caminos mínimos sobre la red viaria real de la isla y cuánto aísla la pendiente a quien va a pie o en bici.

Proyecto de *Optimización y Heurística* (Grado en Ciencia e Ingeniería de Datos, ULPGC, curso 2026–2027).
Autoras: María Báez Marrero, Sara Carrizosa Tomé y Karla Inés Mederos Delgado.

Código, instrucciones y resultados: [repositorio en GitHub](https://github.com/karlameddel/rutas-gran-canaria).

## Mapas interactivos

### Algoritmos y criterios

- [Los cuatro algoritmos sobre la misma consulta](results/maps/algoritmos_drive.html): San Telmo → Faro de Maspalomas en coche, con el trabajo de cada algoritmo.
- [Ruta más corta frente a más rápida](results/maps/criterios_drive.html): en coche.
- [Coche, a pie y en bici](results/maps/modos.html): la misma consulta sobre la red de cada modo.
- [Isócronas en coche](results/maps/isocronas_drive.html) y [a pie](results/maps/isocronas_walk.html): zona alcanzable en 5, 10, 15 y 20 minutos desde San Telmo.

### Pendiente y esfuerzo

- [Ruta más corta frente a la de menor esfuerzo, a pie](results/maps/criterios_walk.html) y [en bici](results/maps/criterios_bike.html).
- [Aislamiento a pie en Las Palmas de Gran Canaria](results/maps/aislamiento_walk_laspalmas.html): los barrios de ladera (El Batán, Guiniguada, Las Rehoyas…) son los más aislados.
- [Aislamiento a pie en la isla](results/maps/aislamiento_walk_isla.html) y [en bici](results/maps/aislamiento_bike_isla.html).

## Resultados principales

- En la red de coche, A* con ALT y 8 landmarks lejanos expande un 81,4 % menos de nodos que Dijkstra y tarda un 48,4 % menos.
- A pie, la pendiente hace perder de media un 15 % de los lugares alcanzables: un 9 % en la costa y un 28 % por encima de los 1000 m.
- En Las Palmas de Gran Canaria lo que aísla es la ladera, no la altitud: hasta un 36 % en El Batán.
- La ruta más corta cuesta de media solo un 1 % más de esfuerzo a pie y un 5 % en bici que la de menor esfuerzo.

## Datos y licencias

- Red viaria y límites: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, bajo licencia ODbL.
- Elevación: produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.
- Fondos de mapa: Esri.
