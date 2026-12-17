# Valores fijos (hardcoding) y qué hacer con ellos

Todo lo que el pipeline "sabe" sin consultarlo a Wikidata está en [`src/authors_db/config.py`](../src/authors_db/config.py)
o en `data/input/overrides.csv`. Fuera de ahí solo quedan patrones de formato (la expresión regular
de apodos entre comillas «X», la de años) y constantes internas sin valor de negocio. Se
distinguen tres tipos, porque cada uno se trata distinto.

## 1. Parámetros de política (decisiones de diseño, no datos)

| Valor | Qué controla | Por qué ese valor | Qué hacer |
|---|---|---|---|
| `MARGIN_RATIOS` (2x, 5x, 10x) | Cuánta más notoriedad (*sitelinks*) necesita el ganador sobre el segundo candidato | Cuanto más débil es la evidencia (etiqueta exacta de varias palabras > alias > una palabra), más margen se exige. Fijados antes de ver la salida; no se ajustaron a la semilla | Mantener. Si se cambian, volver a medir contra `gold_sample.csv` (holdout) |
| `NOTORIETY_RATIO` (3x) | Un homónimo no elegible mucho más famoso (p. ej. el zafiro frente a Sapphire) deja la fila ambigua | Evita elegir a un autor oscuro cuando la búsqueda probablemente se refería a otra cosa | Igual que el anterior |
| `FUZZY_THRESHOLD` (90) | Similitud mínima (rapidfuzz) para candidatos difusos | Los difusos nunca se aceptan solos, solo entran como candidatos para revisar | Mantener |
| `YEAR_TOLERANCE` (1 año) | Diferencia tolerada entre una fecha de la semilla y la de Wikidata | Las fuentes discrepan en uno o dos años por calendario | Mantener |
| `THRESHOLDS` (cobertura >= 90 %, ambiguos <= 5 %...) | Cuándo el informe de calidad marca "fallo" | Umbrales de aceptación del propio informe | Revisarlos con quien consuma los datos |
| `MAX_NOTABLE_WORKS`, `MAX_STORED_INELIGIBLE`, `ENRICH_PER_AMBIGUOUS` | Límites de volumen almacenado | Acotan tamaño y tiempo de peticiones | Mantener |

## 2. Parámetros técnicos (del cliente HTTP y de la API)

`MIN_REQUEST_INTERVAL` (1 s), `MAX_RETRIES`, `BACKOFF_BASE`, `MAX_WAIT`, `MAXLAG`, `SEARCH_LIMIT`,
`SEARCH_LIMIT_WIDE`, `ENTITY_BATCH` y `USER_AGENT`. Siguen las normas de uso de la API de Wikimedia
(<= 1 petición por segundo, respetar `Retry-After` y `maxlag`). **Qué hacer:** nada, salvo que
cambie la fuente. Con un volcado local (ver [escalado](scaling.md)) desaparecen.

## 3. Conocimiento manual (el riesgo real)

Son listas escritas a mano **a partir de esta semilla** y por eso sesgadas hacia ella: con otro
lote de nombres se quedarán cortas.

| Lista | Contenido | Riesgo | Qué hacer |
|---|---|---|---|
| `PLACEHOLDER_KEYS` | «Anónimo», «VV.AA.», «Unknown»... | Otro idioma o grafía no se detecta y se busca como si fuera una persona | Ampliar con los `not_found` y rechazados del informe |
| `ORGANIZATION_KEYS` | RAE, Lonely Planet | Una organización nueva se trata como persona y queda `not_found` o ambigua | **Pasar de lista a regla**: marcar como organización lo que Wikidata tipa así (`P31` → `P279` → `Q43229`). Hoy la resolución ya lo hace, el reconocimiento de la clase no |
| `ROLE_WORDS`, `LEADING_HONORIFICS`, `MULTI_AUTHOR_SEPARATORS` | «(traductor)», «Sir», « y » / « and » | Roles u honoríficos en otros idiomas | Ampliar con ejemplos reales; cada término con un test |
| `GIVEN_NAME_EXONYMS` | Carlos → Charles, Guillermo → William... (14 entradas) | La más sesgada: solo cubre nombres de pila de la semilla y ninguna transliteración | Sustituir por búsqueda de alias en Wikidata, o ampliar con revisión |
| `WRITING_OCCUPATIONS`, `PSEUDONYM_TYPES` | Qué ocupaciones y tipos cuentan como autor (21 y 5 QIDs) | Un autor con una ocupación no listada se rechaza | Revisar los «rechazados por ocupación» del informe y añadir con QID verificado |
| `SCRIPT_LANGUAGES` | Alfabeto del nombre → idioma de búsqueda extra | Alfabetos no cubiertos (devanagari, tailandés) | Ampliar al aparecer |
| `overrides.csv` | 5 correcciones manuales con motivo y fecha | Quedan obsoletas si Wikidata cambia | El informe ya señala las obsoletas (`overrides_stale`); revisarlas en cada ciclo |

### Procedimiento de revisión (mensual o al cargar un lote nuevo)

1. Ejecutar `report` y mirar las filas `not_an_author` y `not_found`, los candidatos rechazados por
   tipo u ocupación, y los ambiguos.
2. Para cada patrón recurrente, añadir el término con un ejemplo y un test.
3. Repetir la ejecución y la evaluación contra la muestra de referencia: la precisión no debe bajar.
4. Si una lista solo crece (organizaciones, exónimos), es la señal de que debe pasar a regla.

### Qué no es hardcoding

Los overrides son datos revisados por una persona, con motivo y fecha, y no tocan el código. Todos
los QIDs de tipos y ocupaciones de `config.py` se verificaron contra las etiquetas de Wikidata el
2026-12-17.
