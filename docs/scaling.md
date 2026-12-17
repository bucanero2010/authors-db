# Escalado y actualización

## Punto de partida (medido)

- 650 filas → 1.891 peticiones a Wikidata (unas 2,9 por fila), ≤ 1 por segundo: unos 40 minutos en
  frío. Con la caché, 0 peticiones y segundos.
- Extrapolación lineal: 100.000 nombres ≈ 290.000 peticiones ≈ 3,4 días; un millón ≈ 5 semanas.
- Lanzar peticiones en paralelo no ayuda: el límite es por cliente, no por conexión.

## Dónde se rompe, y qué hacer (de menor a mayor cambio)

1. **Deduplicar antes de buscar.** Hoy hay 62 grupos de filas con el mismo `name_key` (~10 %).
   Se busca una vez por clave y se reparte el resultado. Gratis, sin cambio de diseño.
2. **Ejecución incremental.** Procesar solo nombres nuevos o cambiados; caducidad por entrada de
   caché y refresco por `source_revision`. Convierte un lote de días en uno de horas.
3. **Índice local de Wikidata.** Volcado filtrado a humanos y pseudónimos con ocupación de
   escritura (una fracción pequeña del total), cargado en SQLite con FTS o en un motor de búsqueda.
   Elimina el límite de 1 petición por segundo y el tiempo de red.
   - Encaja sin tocar el resto: es otro generador que cumple `CandidateGenerator`; `decide()`,
     overrides y almacenamiento no cambian.
   - Riesgo: reproducir la tolerancia de `wbsearchentities` (alias, transliteraciones). Hay que
     repetir la evaluación contra la muestra de referencia antes de cambiar de generador.
4. **Actualización periódica.** Volcado semanal, más la consulta de cambios recientes entre
   volcados; los autores cuya revisión cambió se vuelven a resolver y la diferencia queda en
   `rows_changed_vs_previous_run`.

## Cuellos que no son de red

- **Revisión humana.** Con un 2–2,5 % de ambiguos, 100.000 nombres son unas 2.000–2.500 filas para
  revisar. Es el límite real. Palancas: priorizar la cola por número de obras o notoriedad y que un
  override de un `name_key` resuelva todas sus filas (ya funciona así).
- **Overrides.** Van por `name_key`, no por fila, así que no crecen con las duplicadas. Con un lote
  nuevo hay que revisar cuáles quedan obsoletos.
- **Listas fijas.** Ver [valores fijos](hardcoding.md): se quedan cortas antes que el rendimiento.
- **SQLite.** Un solo escritor es suficiente para millones de filas porque el cuello es la red; si
  hiciera falta concurrencia, el esquema es estándar y pasa a PostgreSQL sin rediseño.

## Calidad al crecer

- Cada ciclo repite la medición contra `gold_sample.csv` y vigila `quality_report.md`. Si la
  precisión del holdout baja, se detiene el refresco.
- Fuentes contradictorias (22 conflictos de nacimiento y 16 de muerte hoy): se guardan todos los
  valores con su precisión en `author_facts` y se informan; no se elige uno en silencio.
- Una segunda fuente (Open Library, VIAF, BNE) solo se añade si el triaje de `not_found` lo
  justifica; hoy no (`docs/not_found_triage.md`). Wikidata ya enlaza esos identificadores.
