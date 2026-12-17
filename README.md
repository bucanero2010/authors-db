# Base de datos de autores

Construye una base de datos enriquecida de autores a partir de una lista de 650 nombres
(`data/input/authors_seed.csv`) con ruido: variantes, erratas, seudónimos, marcadores y homónimos.
Cada nombre se resuelve contra Wikidata con reglas deterministas (sin IA en ejecución) y el
resultado queda en SQLite, con exportaciones CSV/JSONL y un informe de calidad.

## Requisitos

Python 3.12 y `pip install -r requirements.txt` (dentro de un entorno virtual). Hace falta conexión
solo en la primera ejecución: las respuestas de Wikidata se guardan en `.cache/`.

## Cómo ejecutar

Siempre desde la raíz del repositorio.

```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt     # Windows
.venv/bin/python -m pip install -r requirements.txt             # Linux / macOS

.venv\Scripts\python.exe -m authors_db run                      # resolver, enriquecer, exportar
.venv\Scripts\python.exe -m authors_db run --offline            # solo con la caché
.venv\Scripts\python.exe -m authors_db report                   # informe y metrics.json
.venv\Scripts\python.exe -m pytest -q                           # tests (sin red)
```

En Linux, sustituye `.venv\Scripts\python.exe` por `.venv/bin/python`. Una ejecución en frío tarda
unos 40 minutos (1.891 peticiones a ≤ 1 por segundo); con la caché, segundos y 0 peticiones.

## Estructura

```
src/authors_db/   código: seed (normalizar), candidates/ (Wikidata), decide, chain, store, export, report
sql/schema.sql    esquema SQLite
data/input/       semilla, overrides.csv (correcciones revisadas), gold_sample.csv (muestra de referencia)
data/output/      authors.db, authors.csv, authors.jsonl, review_queue.csv, quality_report.md, metrics.json
tests/            pytest con respuestas grabadas (fixtures)
docs/             decisions.md, not_found_triage.md
```

La base de datos tiene `authors` (un registro por autor), `resolutions` (qué se decidió para cada
fila y por qué), `resolution_candidates` (todos los candidatos, también en ambiguos), tablas de
nacionalidades, lenguas y seudónimos, `author_facts` (fechas con precisión) y `runs`.

## Decisiones clave

| Decisión | Elección | Motivo |
|---|---|---|
| Fuente | Solo Wikidata | Datos abiertos (CC0) y enlaza VIAF, ISNI, BNE y Open Library |
| Emparejamiento | Etiqueta exacta > alias > difuso, con margen de notoriedad (2x, 5x, 10x) | Evita elegir un homónimo famoso sin evidencia |
| Ambiguos | No se adivina; se guardan todos los candidatos | Auditable y revisable por una persona |
| Seudónimos | Individuales resuelven a la persona real; colectivos tienen entidad propia | Coherencia con Wikidata |
| No autores | Los marcadores (Anónimo, VV.AA.) son `not_an_author` | No se envían a la búsqueda |
| Autores corporativos | Las organizaciones (RAE, Lonely Planet) tienen su fila con `entity_type = organization` | Aparecen como autor en un catálogo; se detectan por tipo en Wikidata |
| Correcciones | `overrides.csv` mínimo (5 filas), con motivo y fecha | Trazable |
| Almacenamiento | SQLite más CSV/JSONL | Sin servidor; reproducible |
| Ejecución | Determinista, idempotente, con caché | Mismas entradas, mismas salidas |

Detalle, desviaciones del plan y casos concretos en [docs/decisions.md](docs/decisions.md).

## Resultados

Datos de `data/output/metrics.json` y `quality_report.md` (641 filas de personas).

| Medida | Automática | Con overrides |
|---|---|---|
| Cobertura (emparejadas) | 97,0 % | 97,5 % |
| Ambiguas | 2,5 % | 2,0 % |
| No encontradas | 0,5 % | 0,3 % |

- **Precisión** frente a la muestra de referencia: holdout (30 aleatorias, no usadas para ajustar
  reglas) 30/30, IC 95 % de Wilson 88,7 %–100 %. Casos difíciles (dev) 24/30 (62,7 %–90,5 %).
- **Completitud** (555 autores confirmados): descripción 100 %, VIAF 100 %, nombre en inglés 98,0 %,
  año de nacimiento 96,9 %, nombre en español 94,4 %, año de muerte 70,8 %,
  obras notables 83,2 %.
- Las 2 filas no encontradas son nombres presumiblemente inventados (`docs/not_found_triage.md`).

## Limitaciones

- La muestra de referencia fue elaborada y revisada por el autor; con n = 30 y sin casos ambiguos ni no encontrados, el holdout solo mide
  la precisión de las coincidencias y es una cota optimista.
- Los homónimos de una palabra siguen ambiguos por diseño (Dante, Machado, Brontë...). De los 6
  fallos dev, 5 son ambiguos que la muestra resuelve al más conocido (Santa Teresa, David Mitchell,
  Michael Jackson...) y 1 es un falso positivo de confianza alta (Juan Ruiz).
- El margen se mide con *sitelinks* (fama, no intención) y puede fallar con autores poco enlazados.
- Wikidata cambia: hay 22 autores con fechas de nacimiento en conflicto y 16 de muerte; el informe
  los lista y no se corrigen.
- Varias reglas usan listas cortas en `config.py` (marcadores, organizaciones conocidas, variantes de
  nombre de pila, ocupaciones): salen de esta semilla y deben revisarse periódicamente.
- Las obras notables (`P800`, máximo 5 por autor) dependen de Wikidata y solo cubren al 83 % de las
  personas; no hay otras fuentes de datos.
- Dos commits intermedios (4ae7d04 y 26cf203) se subieron con un test en rojo, corregido después.

## Escalado y actualización

La API limita a 1 petición por segundo: 100.000 nombres serían unos 3 días. Camino propuesto:
deduplicar por nombre, ejecutar de forma incremental, cargar un volcado filtrado de Wikidata en un
índice local (el generador de candidatos es intercambiable) y refrescar por revisión. Cada
ciclo incluye una revisión periódica de las listas fijas y de los overrides a partir del informe
(rechazados por tipo u ocupación, ambiguos y no encontrados). Ver `docs/decisions.md`.

## Licencias

Código bajo MIT (`LICENSE`). Datos de Wikidata bajo CC0. De Wikipedia solo se guardan enlaces
(texto CC BY-SA). Open Library (datos abiertos) y VIAF (ODC-BY) solo aparecen como identificadores.
