# Informe de calidad

Generado por `python -m authors_db report` a partir de `data/output/authors.db`.

## Umbrales

| Comprobacion | Valor | Resultado |
|---|---|---|
| Cobertura automatica con Wikidata sola >= 90 % | 96.7 % | cumple |
| Ambiguos automaticos <= 5 % | 2.8 % | cumple |
| No encontrados automaticos <= 3 % | 0.5 % | cumple |
| 100 % de ambiguos con >= 2 candidatos, >= 1 elegible y ninguno seleccionado | 100.0 % | cumple |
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
| ambiguous | 18 |
| matched | 622 |
| not_an_author | 8 |
| not_found | 3 |

## 2. Cobertura (filas de clase `person`)

- Filas: 641; emparejadas: 620 (96.7 %); solo Wikidata: 96.7 %.
- Ambiguos: 18 (2.8 %); no encontrados: 3 (0.5 %).

| Fuente y tipo de coincidencia | Filas |
|---|---|
| wikidata-alias | 48 |
| wikidata-fuzzy | 2 |
| wikidata-label | 570 |

No encontrados (la clasificacion se hace en `docs/not_found_triage.md`):

- 'Lucía Benavente Ortuño' (fila 485)
- 'Cide Hamete Benengeli' (fila 527)
- 'Tomás Ibarrola Sáenz' (fila 556)

Partes de filas con varios autores: {'matched': 2}.

## 3. Candidatos

- Filas en `resolution_candidates`: 2426; media por resolucion: 3.73; media por ambiguo: 6.78.
- Ambiguos con al menos 2 candidatos, 1 elegible y ninguno seleccionado: 100.0 %.
- Candidatos no elegibles por motivo: {'occupation': 294, 'type': 1215}.
- Autores con `confirmed=1`: 553; con `confirmed=0`: 28.

## 4. Precision frente a la muestra de referencia

Pendiente: la muestra de referencia aun no esta validada por una persona. Hasta entonces no se publica ninguna cifra de precision.

Cobertura automatica frente a corregida (por overrides):

| Medida | Automatica | Corregida |
|---|---|---|
| cobertura | 96.7 % | 96.7 % |
| ambiguos | 2.8 % | 2.8 % |
| no encontrados | 0.5 % | 0.5 % |

## 5. Overrides

- Aplicados: {}; obsoletos: 0 [].
- Filas decididas por override: 0.
- Estados solo automaticos: {'ambiguous': 18, 'matched': 622, 'not_an_author': 8, 'not_found': 3}.
- Estados con overrides (corregidos): {'ambiguous': 18, 'matched': 622, 'not_an_author': 8, 'not_found': 3}.

## 6. Completitud por campo (`confirmed=1`, n=553)

| Campo | Con valor |
|---|---|
| name_es | 94.4 % |
| name_en | 98.0 % |
| description | 100.0 % |
| gender | 99.5 % |
| birth_year | 97.1 % |
| death_year | 71.1 % |
| wikipedia_es | 96.8 % |
| wikipedia_en | 99.8 % |
| viaf | 100.0 % |
| isni | 99.6 % |
| openlibrary_id | 96.4 % |
| bne_id | 94.8 % |
| citizenship | 97.8 % |
| language | 99.6 % |
| pseudonym | 26.6 % |

Limitacion conocida: la completitud de obras notables (P800) depende de Wikidata y no se corrige.

## 7. Duplicados

- Grupos de filas con el mismo `author_id`: 59 (128 filas).
- `name_key` que resuelven a autores distintos: 0.

  - wd:Q892: 4 filas
  - wd:Q909: 4 filas
  - wd:Q174880: 3 filas
  - wd:Q298035: 3 filas
  - wd:Q35610: 3 filas
  - wd:Q5878: 3 filas
  - wd:Q7243: 3 filas
  - wd:Q991: 3 filas
  - wd:Q12706: 2 filas
  - wd:Q127332: 2 filas


## 8. Consistencia

| Comprobacion | Casos |
|---|---|
| death_before_birth | 0 |
| lifespan_over_limit | 0 |
| future_dates | 0 |
| birth_conflicts | 22 |
| death_conflicts | 16 |

Ejemplos de conflictos de fecha (todos los valores no descartados):

- Conflictos de birth: 22
  - Graciliano Ramos (wd:Q1392121): +1892-10-02 (rank normal, precision 11, gregorian); +1892-10-27 (rank normal, precision 11, gregorian)
  - Arturo Pérez-Reverte (wd:Q155106): +1951-11-25 (rank normal, precision 11, gregorian); +1951-12-25 (rank normal, precision 11, gregorian)
  - Jin Yong (wd:Q180626): +1924-02-06 (rank normal, precision 11, gregorian); +1924-03-10 (rank normal, precision 11, gregorian)
  - Nâzım Hikmet (wd:Q184906): +1901-11-30 (rank normal, precision 11, gregorian); +1902-01-15 (rank normal, precision 11, gregorian)
  - Roberto Arlt (wd:Q188838): +1900-04-02 (rank normal, precision 11, gregorian); +1900-04-26 (rank normal, precision 11, gregorian)
  - Eileen Chang (wd:Q197155): +1920-09-09 (rank normal, precision 11, gregorian); +1920-09-20 (rank normal, precision 11, gregorian); +1920-09-30 (rank normal, precision 11, gregorian); +1921 (rank normal, precision 9, gregorian)
  - Bapsi Sidhwa (wd:Q2020488): +1936 (rank normal, precision 9, gregorian); +1938-08-11 (rank normal, precision 11, gregorian); +1939-08-11 (rank normal, precision 11, gregorian)
  - Alfonsina Storni (wd:Q238557): +1892-05-22 (rank normal, precision 11, gregorian); +1892-05-29 (rank normal, precision 11, gregorian)
  - Rosario Castellanos (wd:Q260862): +1924 (rank normal, precision 9, gregorian); +1925-05-25 (rank normal, precision 11, gregorian)
  - Tsitsi Dangarembga (wd:Q270837): +1959-02-04 (rank normal, precision 11, gregorian); +1959-02-14 (rank normal, precision 11, gregorian)
- Conflictos de death: 16
  - Chinua Achebe (wd:Q155845): +2013-03-21 (rank normal, precision 11, gregorian); +2013-03-22 (rank normal, precision 11, gregorian)
  - Simone Weil (wd:Q157309): +1943-08-23 (rank normal, precision 11, gregorian); +1943-08-24 (rank normal, precision 11, gregorian)
  - Edward Said (wd:Q201538): +2003-09-24 (rank normal, precision 11, gregorian); +2003-09-25 (rank normal, precision 11, gregorian)
  - Alice Munro (wd:Q234819): +2024-05-13 (rank normal, precision 11, gregorian); +2024-05-14 (rank normal, precision 11, gregorian)
  - Shirley Jackson (wd:Q239910): +1965-08-08 (rank normal, precision 11, gregorian); +1965-09-08 (rank normal, precision 11, gregorian)
  - Carmen Martín Gaite (wd:Q268582): +2000-07-22 (rank normal, precision 11, gregorian); +2000-07-23 (rank normal, precision 11, gregorian)
  - Witold Gombrowicz (wd:Q275175): +1969-07-24 (rank normal, precision 11, gregorian); +1969-07-25 (rank normal, precision 11, gregorian)
  - Roberto Bolaño (wd:Q297532): +2003-07-14 (rank normal, precision 11, gregorian); +2003-07-15 (rank normal, precision 11, gregorian)
  - Ismat Chughtai (wd:Q3080325): +1991-10-24 (rank normal, precision 11, gregorian); +1992 (rank normal, precision 9, gregorian)
  - Saki (wd:Q311526): +1916-11-13 (rank normal, precision 11, gregorian); +1916-11-14 (rank normal, precision 11, gregorian)

## 9. Procedencia

- `git_sha` de la ultima ejecucion: f5a77357c4b42fb5bb5935554f34d05f6429312f; version: 0.1.0.
- `retrieved_at`: de 2026-12-17T12:12:41Z a 2026-12-17T13:18:20Z.
- Peticiones frente a respuestas cacheadas (ultima ejecucion): {'www.wikidata.org': {'cached': 2040, 'requests': 0}}.
- Ejecucion en frio (la de mas peticiones): {'www.wikidata.org': {'cached': 48, 'requests': 1891}}.

## 10. Cambios respecto a la ejecucion anterior

Filas cuyo estado o `author_id` cambio (ejecucion 6): 15. Transiciones: {'matched -> ambiguous': 10, 'not_found -> ambiguous': 3, 'not_found -> matched': 2}.

| seed_id | nombre | estado antes | estado ahora | author_id antes | author_id ahora |
|---|---|---|---|---|---|
| 8 | Clarín | matched | ambiguous | wd:Q312747 |  |
| 211 | Gabo | matched | ambiguous | wd:Q5878 |  |
| 290 | Dostoyevsky | matched | ambiguous | wd:Q991 |  |
| 294 | John Williams | not_found | ambiguous |  |  |
| 327 | Juan Manuel | matched | ambiguous | wd:Q57311 |  |
| 342 | Fígaro | not_found | ambiguous |  |  |
| 370 | Sapphire | not_found | ambiguous |  |  |
| 430 | Machado | matched | ambiguous | wd:Q243771 |  |
| 479 | Rosalía | matched | ambiguous | wd:Q464264 |  |
| 496 | Carlos Dickens | not_found | matched |  | wd:Q5686 |
| 515 | Goytisolo | matched | ambiguous | wd:Q353762 |  |
| 547 | Guillén | matched | ambiguous | wd:Q59837 |  |
| 578 | Brontë | matched | ambiguous | wd:Q127332 |  |
| 635 | Guillermo Shakespeare | not_found | matched |  | wd:Q692 |
| 645 | Dante | matched | ambiguous | wd:Q1067 |  |
