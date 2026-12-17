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
| ambiguous | 15 |
| matched | 625 |
| not_an_author | 9 |
| not_found | 2 |

## 2. Cobertura (filas de clase `person`)

- Filas: 641; emparejadas: 623 (97.2 %); solo Wikidata: 96.6 %.
- Ambiguos: 15 (2.3 %); no encontrados: 2 (0.3 %).

| Fuente y tipo de coincidencia | Filas |
|---|---|
| override | 4 |
| wikidata-alias | 49 |
| wikidata-fuzzy | 2 |
| wikidata-label | 568 |

No encontrados (la clasificacion se hace en `docs/not_found_triage.md`):

- 'Lucía Benavente Ortuño' (fila 485)
- 'Tomás Ibarrola Sáenz' (fila 556)

Partes de filas con varios autores: {'matched': 2}.

## 3. Candidatos

- Filas en `resolution_candidates`: 2480; media por resolucion: 3.81; media por ambiguo: 7.47.
- Ambiguos con al menos 2 candidatos, 1 elegible y ninguno seleccionado: 100.0 %.
- Candidatos no elegibles por motivo: {'occupation': 284, 'type': 1224}.
- Autores con `confirmed=1`: 553; con `confirmed=0`: 21.

## 4. Precision frente a la muestra de referencia

Pendiente: la muestra de referencia aun no esta validada por una persona. Hasta entonces no se publica ninguna cifra de precision.

Cobertura automatica frente a corregida (por overrides):

| Medida | Automatica | Corregida |
|---|---|---|
| cobertura | 96.7 % | 97.2 % |
| ambiguos | 2.8 % | 2.3 % |
| no encontrados | 0.5 % | 0.3 % |

## 5. Overrides

- Aplicados: {'not_an_author': 1, 'select': 4}; obsoletos: 0 [].
- Filas decididas por override: 5.
- Estados solo automaticos: {'ambiguous': 15, 'matched': 621, 'not_an_author': 8, 'not_found': 2}.
- Estados con overrides (corregidos): {'ambiguous': 15, 'matched': 625, 'not_an_author': 9, 'not_found': 2}.

## 6. Completitud por campo (`confirmed=1`, n=553)

| Campo | Con valor |
|---|---|
| name_es | 94.4 % |
| name_en | 98.0 % |
| description | 100.0 % |
| gender | 99.3 % |
| birth_year | 96.9 % |
| death_year | 70.9 % |
| wikipedia_es | 96.8 % |
| wikipedia_en | 99.8 % |
| viaf | 100.0 % |
| isni | 99.6 % |
| openlibrary_id | 96.2 % |
| bne_id | 94.6 % |
| citizenship | 97.7 % |
| language | 99.5 % |
| pseudonym | 26.6 % |

Limitacion conocida: la completitud de obras notables (P800) depende de Wikidata y no se corrige.

## 7. Duplicados

- Grupos de filas con el mismo `author_id`: 62 (134 filas).
- `name_key` que resuelven a autores distintos: 0.

  - wd:Q5878: 4 filas
  - wd:Q892: 4 filas
  - wd:Q909: 4 filas
  - wd:Q991: 4 filas
  - wd:Q35610: 3 filas
  - wd:Q7243: 3 filas
  - wd:Q12706: 2 filas
  - wd:Q127332: 2 filas
  - wd:Q131333: 2 filas
  - wd:Q134798: 2 filas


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

- `git_sha` de la ultima ejecucion: 26cf203180cc522cdf564869a17c0b9c6ab2bec4; version: 0.1.0.
- `retrieved_at`: de 2026-12-17T12:12:41Z a 2026-12-17T14:12:14Z.
- Peticiones frente a respuestas cacheadas (ultima ejecucion): {'www.wikidata.org': {'cached': 2711, 'requests': 0}}.
- Ejecucion en frio (la de mas peticiones): {'www.wikidata.org': {'cached': 48, 'requests': 1891}}.

## 10. Cambios respecto a la ejecucion anterior

Filas cuyo estado o `author_id` cambio (ejecucion 10): 5. Transiciones: {'ambiguous -> matched': 3, 'matched -> matched': 1, 'not_found -> not_an_author': 1}.

| seed_id | nombre | estado antes | estado ahora | author_id antes | author_id ahora |
|---|---|---|---|---|---|
| 342 | Fígaro | ambiguous | matched |  | wd:Q298773 |
| 370 | Sapphire | ambiguous | matched |  | wd:Q461075 |
| 479 | Rosalía | ambiguous | matched |  | wd:Q464264 |
| 527 | Cide Hamete Benengeli | not_found | not_an_author |  |  |
| 529 | H. Bustos Domecq | matched | matched | wd:Q298035 | wd:Q2632474 |
