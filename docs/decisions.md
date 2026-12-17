# Decisiones y desviaciones

Este documento recoge las decisiones del proyecto (D1-D13 se completan al final) y,
sobre todo, las **desviaciones respecto al plan** detectadas al implementarlo.

## Desviaciones y verificaciones contra Wikidata

- **QIDs de tipos de seudónimo.** Verificados contra Wikidata el 2026-12-17: seudónimo
  `Q61002`, seudónimo literario `Q127843`, seudónimo colectivo `Q16017119`, *house name*
  `Q19913602` (Ellery Queen, Carolyn Keene y Franklin W. Dixon son de este tipo) y heterónimo
  `Q1136342`. Algunos QIDs que se barajaron al principio eran incorrectos (`Q1126443` es un
  nombre de pila) y se descartaron.
- **Ellis Bell -> Q80137.** Wikidata confirma que `Q80137` es Emily Brontë (Ellis Bell es su
  seudónimo), por lo que la resolución a la persona real es la prevista por D2c.
- **Ocupaciones.** Además de la lista del plan se aceptan: cuentista `Q15949613`, autor de
  novela negra `Q10297252`, crítico literario `Q4263842`, autor de no ficción `Q15980158`,
  prosista `Q12144794`, memorialista `Q11774156` y columnista `Q1086863`. Cada QID se
  comprobó por su etiqueta.
- **Idioma adicional por escritura.** Si el nombre usa un alfabeto no latino (p. ej. cirílico)
  se busca también en el idioma correspondiente (`ru`, ...), porque `wbsearchentities` no
  encuentra "Фёдор Достоевский" buscando solo en `es` y `en`.
- **Pista de la búsqueda.** Si `wbsearchentities` devuelve un acierto cuyo texto coincide
  exactamente con el nombre (en cualquier idioma), se usa como nivel T1/T2. Así
  "Mary Wollstonecraft Godwin" y "Lucila Godoy Alcayaga" se reconocen como alias aunque no
  se descarguen los alias en ese idioma.
- **Nivel T3.** `token_set_ratio` vale 100 cuando los tokens de un lado contienen los del
  otro. Se excluyen los alias más cortos que están contenidos en la consulta (el alias
  "Cela" no debe emparejar "Cela Conde"). El umbral (90) no se ha tocado.
- **Mary Wollstonecraft Godwin.** Wikidata tiene como alias exacto de dos personas elegibles
  a "Mary Wollstonecraft Godwin": Mary Shelley (`Q47152`, 137 *sitelinks*) y Mary
  Wollstonecraft (`Q101638`, 132). Aplicando las reglas sin adivinar es `ambiguous`; el plan
  espera `Q47152`; se deja `ambiguous` a propósito, sin override (ver "Sin override a propósito").
- **Caché de entidades.** De cada entidad solo se conservan las propiedades usadas y se
  eliminan referencias y calificadores, para reducir el tamaño de la caché y de las *fixtures*.
- **Escritura idempotente.** `Store.save` reemplaza las tablas derivadas en una sola
  transacción en lugar de hacer *upserts* fila a fila; con la misma entrada produce la misma
  base de datos. `retrieved_at` procede de la marca de tiempo de la respuesta en la caché
  HTTP, de modo que no cambia entre ejecuciones.
- **Columnas extra en `resolutions`.** Se añaden `name` (nombre de la parte resuelta) y
  `reason` (regla que decidió), útiles para revisar; el resto sigue el esquema del plan.
- **Fechas.** Con precisión inferior a un año (década, siglo) se guarda la fecha truncada a
  ese año con su precisión, pero `*_year` queda vacío para no presentar como exacto algo que
  no lo es.
- **Ambiguo con un solo elegible (superado).** La primera versión convertía en `not_found` los
  ambiguos con un único candidato elegible. Ya no ocurre: `decide()` los deja `ambiguous` con el
  motivo correspondiente (p. ej. `notable_ineligible_homonym`) y los candidatos guardados.
  "John Williams" es `ambiguous`; "Fígaro" y "Sapphire" se resuelven con override.
- **Ocupación "diarista".** `Q18939491` se añade a las ocupaciones de escritura: sin ella
  Ana Frank se rechazaba por ocupación. Verificado contra Wikidata.
- **Consulta a la caché.** `requests-cache` con `only_if_cached=True` devolvía 504 para
  entradas que sí existían. El cliente consulta ahora la caché directamente por su clave, de
  modo que la segunda ejecución hace 0 peticiones y `--offline` funciona.
- **Etiquetas de países, lenguas y géneros.** Se piden con `wbgetentities` (`props=labels`) en
  lotes de 50 tras resolver todas las filas; `es` con respaldo en `en`.
- **Coincidencias que el plan esperaba y no se dan solas.** "Mary Wollstonecraft Godwin"
  queda `ambiguous` (ver arriba). "Machado" queda `ambiguous` (`single_token_nonunique`) y
  "Juan Ruiz" (fila 595) se resuelve al Arcipreste de Hita (`Q434597`) por *label* único; el plan
  listaba ambos entre los ambiguos posibles. Para "Juan Ruiz" la muestra de referencia espera
  otra persona (`Q356532`): es el único error de alta confianza de la parte dev. No se fuerza nada: se señalan en la muestra de referencia propuesta.

## Iteración 2 (delta v3.1)

- **Candidatos guardados (A1).** Se guardan todos los elegibles con coincidencia de nombre
  (ordenados primero) y como máximo 3 no elegibles, los de etiqueta exacta antes. Los candidatos
  sin coincidencia de nombre (resultados de búsqueda por descripción) ya no se guardan.
  `resolutions.n_eligible_found` cuenta los elegibles guardados. Las consultas de una palabra
  buscan con `limit=20` y, además, siempre con la búsqueda CirrusSearch restringida a tipos
  elegibles (si no, "Machado" no devuelve a Manuel Machado, tapado por lugares y obras).
- **Reglas (A2, A3, A4).** T3 no usa margen de notoriedad: varios T3 son `ambiguous`
  (`fuzzy_subset` si alguno es un nombre parcial). Una palabra suelta solo se acepta con T1
  único (`unique_label`) o T2 único sin otros elegibles en T2/T3 (`unique_alias`, `medium`).
  `resolutions.reason` es ahora un código (el texto libre pasó a `reason_detail`). Se añaden tres
  códigos al listado del delta: `unique_fuzzy` (un único T3 aceptado, `medium`),
  `seed_class_not_author` (marcadores, organizaciones y fila vacía) y el ya previsto `override`.
- **Desviación: margen de 10x para una palabra en T1.** "Voltaire" tiene dos elegibles con
  etiqueta exacta (el escritor, 259 *sitelinks*, y el músico Aurelio Voltaire, 20, por ser
  guionista). Con "T1 único" estricto quedaría `ambiguous`, contra el test de regresión pedido.
  Se acepta solo si el primero tiene al menos 10x los *sitelinks* del segundo
  (`notability_margin`, `medium`). Es la única excepción a "una palabra, sin margen".
- **Resultados que las reglas dan y el delta no esperaba.** "Dostoyevsky" (T2 con parientes
  elegibles en T3) y "Santa Teresa" (un único alias, Teresa de Jesús) no se resuelven como
  esperaba el plan v3/delta: la primera pasa a `ambiguous` por ser de una palabra; la segunda
  es `matched` (alias único, los demás homónimos son lugares no elegibles). "H. Bustos Domecq"
  es alias exacto de dos elegibles (Honorio Bustos Domecq, Q2632474, y Bioy Casares, Q298035)
  y el margen de notoriedad elige a Bioy Casares: es un falso positivo conocido que necesita
  override (A10). Q2632474 ya es elegible: su P31 es seudónimo colectivo (`Q16017119`), por lo
  que A7 no requiere cambios en `config.py`.
- **Variantes de nombre de pila (A6).** Diccionario `GIVEN_NAME_EXONYMS` de 14 entradas, usado
  solo cuando la consulta tal cual no da ningún elegible. El resultado es como mucho T2, con
  confianza `medium` y `reason='given_name_variant'`. Sesgo: sale de los casos de la semilla
  (Carlos Dickens, Guillermo Shakespeare, Juan Jacobo Rousseau...), no cubre apellidos ni
  transliteraciones, y puede probar variantes inútiles ("Tomás" -> "Thomas") sin resultado.
- **Limitaciones aceptadas.** Una palabra suelta en T3 va a revisión (más carga manual); los
  ambiguos se dejan sin resolver a propósito; las métricas automáticas pueden empeorar porque
  ahora miden mejor.

## Instalación en entorno limpio (A9)

Comprobado el 2026-12-17 con Python 3.12.10: `python -m venv <directorio fuera del repo>`,
`pip install -r requirements.txt` y, desde la raíz del repositorio, `python -m authors_db --help`
(salida correcta, código 0) y `pytest -q` (196 pasan, 1 se omite; cifra de ese día, hoy son 245). El
entorno temporal se borró.

Nota para el README: **ejecutar siempre desde la raíz del repositorio**. `requirements.txt`
termina en `-e .`, de modo que instala también el paquete `authors_db` en modo editable y no hace
falta tocar `PYTHONPATH`.

## Iteración 3 (delta v3.2)

Cambios de reglas (commits 15-17) y overrides revisados (commit 18).

- **Precedencia exacta.** Un T1 (etiqueta exacta) o T2 (alias exacto) único gana a rivales
  difusos (T3). Así Gabo (Q5878), Clarín (Q312747) y Dostoyevsky (Q991) se resuelven por reglas.
  Los apodos entre comillas «X» cuentan como alias. Juan Manuel sigue ambiguo (solo hay
  coincidencias difusas).
- **Búsqueda ampliada.** Si una consulta tiene muchos homónimos (>= 3 elegibles) se repite con
  límite 20. Santa Teresa queda ambigua y entre los candidatos aparece Teresa de Lisieux (Q181715).
- **Márgenes de notoriedad por nivel**: T1 de varias palabras 2x, T2 (alias) 5x, T1 de una
  palabra 10x; T3 nunca se decide por margen. El ratio observado se guarda en `reason_detail`.
  En T1 solo compiten rivales del mismo nivel; en T2 compiten todos los elegibles.
  Los márgenes no se ajustaron mirando la salida de la semilla.
- **Excepción de una palabra**: Voltaire, Petrarca, Eurípides, Safo (Sappho) y Heródoto se aceptan
  por margen T1 >= 10x (todos con ratio >= 12.9). El test de contrato comprueba el ratio mínimo
  por nivel en lugar de limitar el número de casos.
- **Thomas Mann y Ma Jian (corregido)**: en la primera versión de esta iteración pasaron a
  ambiguos, y se explicó por error como un efecto de "más homónimos elegibles". La causa real era
  una pista de búsqueda espuria: `wbsearchentities` devuelve a Thomas Hardy (Q132805) con
  `match.language="hif"` (hindi de Fiyi), tipo label y texto "Thomas Mann"; el generador usaba esa
  pista sin mirar el idioma y ascendía a Hardy a T1, con ratio Mann/Hardy 1,4 < 2x (Ma Jian
  igual frente a Muhammad Ma Jian, Q2474573). Arreglo: una pista de un idioma no buscado
  (distinto de es, en, el del alfabeto y `mul`) se ignora si otro candidato elegible ya coincide
  exactamente por los idiomas buscados; si no hay otro, se conserva (Ernesto Che Guevara solo es
  etiqueta en `jv`, S. Y. Agnon solo es alias en `hr`; una regla más estricta los perdía).
  Ahora ambos se resuelven por `unique_label`. Esta es una desviación de la regla literal
  "ignorar idiomas no buscados", justificada por esos dos casos reales.
- **Overrides (5, todos no redundantes, con `reason` y `reviewed_at`)**: Fígaro -> Larra
  (Q298773), Sapphire -> Q461075, Rosalía -> Q464264, H. Bustos Domecq -> Q2632474 (las reglas
  elegían a Bioy Casares, Q298035, porque ambos solo tienen el alias) y Cide Hamete Benengeli ->
  `not_an_author` (personaje ficticio). QIDs verificados contra Wikidata.
- **Sin override a propósito**: Dante, Brontë, Machado, Guillén, Goytisolo, Juan Manuel,
  Shelley, John Gardner, Michael Jackson, John Williams y Mary Wollstonecraft Godwin.
  Juan Ruiz se resuelve por reglas (etiqueta única elegible), no queda ambiguo.
- **Informe**: las cifras automáticas se calculan con `rules_status` (estado previo a los
  overrides); cifras actuales en `data/output/metrics.json` (ver README).

## Autores corporativos

Decisión del autor del proyecto: una organización que figura como autor (Real Academia Española,
Lonely Planet) tiene su fila en `authors`, con `entity_type = organization` y sin campos de persona
(género, fechas). `chain._resolve_organization` usa `WikidataGenerator.organization_candidates`: busca
por nombre y acepta una entidad cuando sus tipos `P31` llegan a *organización* (`Q43229`) por
`P279` (hasta 6 niveles), con etiqueta o alias exactos y el mismo margen de notoriedad. Si Wikidata
no tiene una organización que coincida, la fila queda `not_an_author`. El reconocimiento de la clase
`organization` sigue saliendo de una lista corta (`ORGANIZATION_KEYS`); lo que se resuelve desde
Wikidata es el registro, no la clasificación. La completitud del informe se calcula solo para
personas.

## Escalado y actualización

Estado actual: peticiones a la API pública de Wikidata (<= 1 por segundo) con caché local. En frío,
650 filas costaron 1.891 peticiones (unos 40 minutos); la segunda ejecución hace 0. A ese ritmo
100.000 nombres serían unos 3 días y un millón unas 5 semanas.

Camino propuesto, de menor a mayor cambio (no implementado):

1. **Deduplicar por `name_key`** antes de buscar (hoy hay 62 grupos con el mismo autor).
2. **Ejecución incremental**: solo nombres nuevos o cambiados, con caducidad por entrada de caché
   y refresco por `source_revision`.
3. **Índice local de Wikidata** (volcado filtrado a humanos con ocupación de escritura, cargado en
   SQLite con FTS o en un motor de búsqueda). Es un generador nuevo que cumple el protocolo
   `CandidateGenerator`; `decide()`, overrides y almacenamiento no cambian. Riesgo: reproducir la
   tolerancia de `wbsearchentities` (alias, transliteraciones), por lo que habría que repetir la
   evaluación contra la muestra de referencia.
4. **Actualización periódica**: volcado semanal más consulta de cambios recientes entre volcados;
   los overrides siguen como cola revisada por una persona.
5. **Revisión periódica de las listas fijas** (por ejemplo, mensual, o al cargar un lote nuevo).
   Las listas de `config.py` son conocimiento manual y se quedan cortas con datos nuevos:
   `PLACEHOLDER_KEYS`, `ORGANIZATION_KEYS`, `ROLE_WORDS`, `GIVEN_NAME_EXONYMS`, honoríficos,
   separadores de multiautor, ocupaciones y tipos elegibles, y `overrides.csv`. Procedimiento:
   a partir del informe, revisar las filas `not_an_author` y `not_found`, los candidatos rechazados
   por tipo u ocupación y los ambiguos; proponer términos nuevos con ejemplos; añadirlos con su
   motivo y fecha; repetir la ejecución y la evaluación contra la muestra de referencia, y revisar
   los overrides obsoletos que el informe ya señala. Las clases de entrada que se puedan inferir de
   Wikidata (como las organizaciones) deben pasar de lista a regla.

Decisión del autor: no se añade otra fuente de datos (Open Library, VIAF, BNE); Wikidata es el nodo
que enlaza esos identificadores y se mantiene como única fuente. Ver `docs/not_found_triage.md`.

## Limitaciones conocidas

- La muestra de referencia (`data/input/gold_sample.csv`, 30 holdout + 30 dev) fue elaborada y revisada por el autor. La
  precisión del holdout es una cota optimista: n=30 y casos mayoritariamente claros. En dev (casos
  difíciles) el pipeline deja ambiguos varios homónimos que la muestra resuelve al autor más conocido.
- Los márgenes de notoriedad usan sitelinks como proxy y pueden fallar en autores poco enlazados.
- Los homónimos de una sola palabra siguen ambiguos por diseño (Dante, Machado...). Los fallos de
  la parte dev son sobre todo homónimos de varias palabras (Santa Teresa, David Mitchell, Michael
  Jackson...) que la muestra resuelve al más conocido y el pipeline deja ambiguos, más un falso
  positivo de confianza alta (Juan Ruiz).
- Una organización ambigua se queda como `not_an_author` sin pasar por la cola de revisión, y los
  overrides no se aplican a organizaciones.
- Una pista de búsqueda en un idioma no buscado se conserva si nadie más coincide; podría
  ascender a un homónimo erróneo cuando no exista ningún candidato exacto en es/en.
- Obras notables: `author_notable_works` guarda como máximo 5 valores de `P800` por autor
  confirmado (rango preferido primero, sin los desaconsejados); es el primer recorte, sin
  ordenar por relevancia propia.
