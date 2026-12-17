# Base de datos de autores

Construye una base de datos enriquecida de autores a partir de una lista de 650 nombres
(`data/input/authors_seed.csv`) con ruido: variantes, erratas, seudónimos, marcadores y homónimos.
Cada nombre se resuelve contra Wikidata con reglas deterministas (sin IA en ejecución) y el
resultado queda en SQLite, con exportaciones CSV/JSONL y un informe de calidad.

## Cómo funciona, en una imagen

```mermaid
flowchart TD
    A["📋 <b>1. Lista de nombres</b><br/>650 nombres, con erratas, apodos<br/>y nombres repetidos"]
    B["🧹 <b>2. Limpieza</b><br/>Se arreglan mayúsculas y símbolos.<br/>Se descartan cosas que no son personas<br/>(«Anónimo», «VV.AA.»)"]
    C["🔎 <b>3. Búsqueda en Wikidata</b><br/>La enciclopedia abierta de datos.<br/>Se buscan todas las personas<br/>que podrían ser ese nombre"]
    D{"⚖️ <b>4. Decisión</b><br/>¿Hay un candidato claro?<br/>Reglas fijas, sin inteligencia artificial"}
    E["✅ <b>Autor identificado</b><br/>Se guardan fechas, países,<br/>idiomas y obras principales"]
    F["❓ <b>Dudoso</b><br/>Varias personas posibles.<br/>No se adivina: lo revisa una persona"]
    G["🚫 <b>No encontrado</b><br/>Probablemente un nombre inventado"]
    H["✍️ <b>5. Revisión humana</b><br/>Una persona corrige los casos<br/>dudosos (archivo overrides.csv)"]
    I[("🗄️ <b>6. Base de datos</b><br/>Un registro por autor<br/>y el motivo de cada decisión")]
    J["📊 <b>7. Resultados</b><br/>Tablas CSV y JSONL<br/>e informe de calidad"]

    A --> B --> C --> D
    D -->|"Sí"| E
    D -->|"Dudoso"| F
    D -->|"Nada"| G
    F --> H
    G --> H
    H --> I
    E --> I
    I --> J

    classDef paso fill:#e8f1fb,stroke:#3b78c4,color:#10304f
    classDef ok fill:#e6f6ea,stroke:#2e8b4a,color:#0f3a1c
    classDef duda fill:#fff4d6,stroke:#d09a00,color:#4a3600
    classDef no fill:#fde8e8,stroke:#c0392b,color:#4d1410
    class A,B,C,D,I,J paso
    class E ok
    class F,H duda
    class G no
```

**En una frase:** el programa toma una lista desordenada de nombres, busca cada uno en una
enciclopedia abierta, decide con reglas claras cuándo está seguro y deja para una persona los casos
dudosos. Todo queda registrado y se puede repetir con el mismo resultado.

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

| Decisión | Por qué | Alternativa descartada |
|---|---|---|
| Solo Wikidata | Datos abiertos (CC0) que ya enlazan VIAF, ISNI, BNE y Open Library | Encadenar fuentes: el triaje de `not_found` mostró que no aportaría nada |
| Reglas deterministas, sin IA en ejecución | Mismas entradas, mismas salidas; cada decisión es auditable | Un LLM que elija candidato: no reproducible ni explicable |
| Etiqueta exacta > alias > difuso, con margen de notoriedad (2x, 5x, 10x) | Evita elegir a un homónimo famoso sin evidencia | Elegir siempre el más famoso |
| Los ambiguos no se adivinan | Se guardan todos los candidatos y una persona decide | Forzar una respuesta: baja la precisión sin avisar |
| Seudónimos a la persona real; marcadores y organizaciones con tratamiento propio | Coherencia con Wikidata y con un catálogo (RAE y Lonely Planet son autores) | Descartarlos como ruido |
| Correcciones en `overrides.csv` (5 filas, con motivo y fecha) | Trazables y fuera del código | Casos particulares dentro de las reglas |
| SQLite más CSV/JSONL | Sin servidor y fácil de inspeccionar | Un servidor de base de datos para 650 filas |
| Ejecución idempotente con caché de HTTP | Repetible en segundos y respetuosa con la API | Peticiones sin caché |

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
- Las listas fijas de `config.py` salen de esta semilla: ver «Valores fijos» más abajo.
- Las obras notables (`P800`, máximo 5 por autor) dependen de Wikidata y solo cubren al 83 % de las
  personas; no hay otras fuentes de datos.
- Dos commits intermedios (4ae7d04 y 26cf203) se subieron con un test en rojo, corregido después.

## Valores fijos

Lo que el pipeline sabe sin consultar Wikidata está en `config.py` y `overrides.csv`: **política**
(márgenes 2x/5x/10x, umbral difuso; se miden con la muestra), **técnico** (límites de la API; un
índice local los elimina) y **conocimiento manual** (marcadores, organizaciones, roles, exónimos,
ocupaciones; sesgado a esta semilla). Se revisa desde el informe y lo que solo crece pasa a regla
(las organizaciones, por tipo en Wikidata). Inventario en [docs/hardcoding.md](docs/hardcoding.md).

## Escalado y actualización

Medido: 1.891 peticiones para 650 filas (≈ 2,9 por fila, ≤ 1/s): 100.000 nombres serían unos 3,4
días. Propuesto, no implementado, de menor a mayor cambio:
- **Deduplicar** por `name_key` antes de buscar (hoy ~10 % de filas repetidas).
- **Incremental**: solo nombres nuevos o cambiados, con caducidad de caché y refresco por revisión.
- **Índice local** de un volcado de Wikidata filtrado a personas con ocupación de escritura; solo
  cambia el generador de candidatos, y se vuelve a medir contra la muestra de referencia.
- **Actualización** semanal con los cambios entre volcados; los overrides siguen como cola humana.
- **Límite real**: la revisión humana (≈ 2.000 ambiguos por cada 100.000 nombres), no la red.

Detalle en [docs/scaling.md](docs/scaling.md).

## Licencias

Código bajo MIT (`LICENSE`). Datos de Wikidata bajo CC0. De Wikipedia solo se guardan enlaces
(texto CC BY-SA). Open Library (datos abiertos) y VIAF (ODC-BY) solo aparecen como identificadores.
