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
  espera `Q47152`, que podrá fijarse con un *override* revisado (commit 11).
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
