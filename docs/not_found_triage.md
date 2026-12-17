# Triaje de `not_found` y puerta de decisión de una segunda fuente

Estado de `data/output/authors.db` tras incorporar los autores corporativos.

## Filas `not_found`

| seed_id | Nombre | Candidatos en Wikidata | Clasificación |
|---|---|---|---|
| 485 | Lucía Benavente Ortuño | 0 | nombre presumiblemente inventado |
| 556 | Tomás Ibarrola Sáenz | 0 | nombre presumiblemente inventado |

Las dos filas tienen 0 candidatos en `wbsearchentities` (es y en), incluso sin filtrar por
elegibilidad, y siguen el patrón de nombre compuesto con dos apellidos que no corresponde a ningún
autor conocido. No se ha comprobado en otras fuentes (ver más abajo), así que "inventado" es una
conclusión razonable, no una verificación.

Las filas `not_an_author` (7) no son omisiones: cinco marcadores (Anónimo, Desconocido, VV.AA.,
Anonymous, Various Authors), una fila vacía y Cide Hamete Benengeli (override, personaje ficticio).
Las dos organizaciones de la semilla (Real Academia Española, Lonely Planet) se resuelven como
autores corporativos y tienen su fila en `authors` (ver `docs/decisions.md`).

## Puerta de decisión de Open Library

Criterio del plan: añadir una segunda fuente solo si dejara resolver al menos 5 autores reales
omitidos por Wikidata. Resultado: **0 omitidos reales** (las 2 filas `not_found` no parecen
personas reales). La puerta no se cumple y **no se añade ninguna otra fuente**. Es además una
decisión explícita del autor del proyecto: Wikidata es la única fuente de datos.

Consecuencias:

- `LOW_CONFIDENCE_SOURCES` en `chain.py` queda como punto de extensión sin uso.
- Los autores sin ficha en Wikidata no tendrían solución con este diseño; en este conjunto no hay.
