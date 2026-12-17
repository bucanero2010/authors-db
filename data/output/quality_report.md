# Informe de calidad

Generado por `python -m authors_db report` a partir de `data/output/authors.db`.

## Umbrales

| Comprobacion | Valor | Resultado |
|---|---|---|
| Cobertura con Wikidata sola >= 90 % | 98.0 % | cumple |
| Ambiguos <= 5 % | 0.8 % | cumple |
| No encontrados <= 3 % | 1.2 % | cumple |
| 100 % de ambiguos con >= 2 candidatos elegibles | 100.0 % | cumple |
| 0 coincidencias automaticas con no elegibles | 0 | cumple |
| Fuentes secundarias <= 2 % | 0.0 % | cumple |
| Precision matched alta/media >= 95 % | n/d | pendiente |

## 1. Trazabilidad

- Filas de la semilla: 650; resoluciones: 651; semillas sin resolucion: 0.

| Clase de semilla | Filas |
|---|---|
| empty | 1 |
| multi_author | 1 |
| organization | 2 |
| person | 641 |
| placeholder | 5 |

| Estado | Resoluciones |
|---|---|
| ambiguous | 5 |
| matched | 630 |
| not_an_author | 8 |
| not_found | 8 |

## 2. Cobertura (filas de clase `person`)

- Filas: 641; emparejadas: 628 (98.0 %); solo Wikidata: 98.0 %.
- Ambiguos: 5 (0.8 %); no encontrados: 8 (1.2 %).

| Fuente y tipo de coincidencia | Filas |
|---|---|
| wikidata-alias | 52 |
| wikidata-fuzzy | 6 |
| wikidata-label | 570 |

No encontrados (la clasificacion se hace en `docs/not_found_triage.md`):

- 'John Williams' (fila 294)
- 'Fígaro' (fila 342)
- 'Sapphire' (fila 370)
- 'Lucía Benavente Ortuño' (fila 485)
- 'Carlos Dickens' (fila 496)
- 'Cide Hamete Benengeli' (fila 527)
- 'Tomás Ibarrola Sáenz' (fila 556)
- 'Guillermo Shakespeare' (fila 635)

Partes de filas con varios autores: {'matched': 2}.

## 3. Candidatos

- Filas en `resolution_candidates`: 2651; media por resolucion: 4.07; media por ambiguo: 5.0.
- Ambiguos con al menos 2 candidatos elegibles: 100.0 %.
- Candidatos no elegibles por motivo: {'occupation': 330, 'type': 1533}.
- Autores con `confirmed=1`: 554; con `confirmed=0`: 11.

## 4. Precision frente a la muestra de referencia

Pendiente: la muestra de referencia aun no esta validada por una persona. Hasta entonces no se publica ninguna cifra de precision.

## 5. Overrides

- Aplicados: {}; obsoletos: 0 [].
- Filas decididas por override: 0.
- Estados solo automaticos: {'ambiguous': 5, 'matched': 630, 'not_an_author': 8, 'not_found': 8}.
- Estados con overrides (corregidos): {'ambiguous': 5, 'matched': 630, 'not_an_author': 8, 'not_found': 8}.

## 6. Completitud por campo (`confirmed=1`, n=554)

| Campo | Con valor |
|---|---|
| name_es | 94.4 % |
| name_en | 98.0 % |
| description | 100.0 % |
| gender | 99.5 % |
| birth_year | 97.1 % |
| death_year | 70.9 % |
| wikipedia_es | 96.8 % |
| wikipedia_en | 99.8 % |
| viaf | 100.0 % |
| isni | 99.6 % |
| openlibrary_id | 96.4 % |
| bne_id | 94.8 % |
| citizenship | 97.8 % |
| language | 99.6 % |
| pseudonym | 26.5 % |

Limitacion conocida: la completitud de obras notables (P800) depende de Wikidata y no se corrige.

## 7. Duplicados

- Grupos de filas con el mismo `author_id`: 63 (139 filas).
- `name_key` que resuelven a autores distintos: 0.

  - wd:Q5878: 4 filas
  - wd:Q892: 4 filas
  - wd:Q909: 4 filas
  - wd:Q991: 4 filas
  - wd:Q127332: 3 filas
  - wd:Q174880: 3 filas
  - wd:Q298035: 3 filas
  - wd:Q35610: 3 filas
  - wd:Q7243: 3 filas
  - wd:Q1067: 2 filas


## 8. Consistencia

| Comprobacion | Casos |
|---|---|
| death_before_birth | 0 |
| lifespan_over_limit | 0 |
| future_dates | 0 |
| birth_conflicts | 22 |
| death_conflicts | 16 |

## 9. Procedencia

- `git_sha` de la ultima ejecucion: d1ca952a7d3edbf116f7aae467f8c69e7bd3d75c; version: 0.1.0.
- `retrieved_at`: de 2026-12-17T12:12:41Z a 2026-12-17T12:55:47Z.
- Peticiones frente a respuestas cacheadas (ultima ejecucion): {'www.wikidata.org': {'cached': 1939, 'requests': 0}}.
- Ejecucion en frio (la de mas peticiones): {'www.wikidata.org': {'cached': 48, 'requests': 1891}}.
