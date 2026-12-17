# Uso de IA

El pipeline no usa IA en ejecución: es determinista y reproducible. La IA (Claude Code) intervino
solo durante el desarrollo.

## Reparto de trabajo

| Área | Yo | IA |
|---|---|---|
| Planteamiento | Objetivo, estados de salida (`resolved` / `ambiguous` / `not_found`), criterios de aceptación | — |
| Exploración de la semilla | Leer el perfilado y decidir qué trampas importan | Perfilado de la semilla y primera lista de casos problemáticos |
| Arquitectura | Propuesta inicial (Wikidata, SQLite + CSV/JSONL, caché) y elección final | Alternativas y riesgos de mi propuesta |
| Reglas de decisión | Política de ambiguos, precedencia exacta > difusa, márgenes de notoriedad | Ajuste de umbrales sobre `dev` |
| Implementación | Especificación de las reglas y unos 10 casos de oro | Código, resto de tests, CI |
| Evaluación | Revisión manual de todas las etiquetas de referencia | Etiquetado inicial de la muestra |

## Decisiones clave

- **Ambiguos sin adivinar:** un falso positivo es peor que un ambiguo, que se resuelve a mano en
  segundos.
- **La exacta gana a la difusa:** si no, un homónimo famoso tapa a un autor poco conocido.
- **10x de margen para nombres de una palabra** ("Clarín", "Santa Teresa"): colisionan con
  demasiadas entidades.
- **Rechacé** añadir Open Library o VIAF: los `not_found` eran sobre todo errores de la semilla.

## Cómo trabajé con la IA

- **Contexto explícito:** un plan breve con objetivo, reglas y criterios de aceptación. Cada
  sesión arranca del plan, no de la conversación anterior.
- **Bucles de retroalimentación:** cada cambio se cierra con una señal objetiva (tests, casos de
  oro, informe de calidad), no con «parece que funciona». La IA itera sola hasta que pasa.
- **Subagentes con contexto aislado:**
  - un etiquetador que no ve la salida del pipeline, para que no copie sus errores;
  - un revisor de solo lectura que compara el resultado con los criterios del plan.

## Verificación

- **Casos de oro:** los escribí yo y la IA no podía cambiarlos; si fallaban, se cambiaba el código.
- **Informe de calidad** en cada ejecución, con comparación contra la anterior: toda fila que
  cambia debe explicarse por un cambio de regla.
- **Diagnósticos de la IA comprobados contra la API.** Uno era incorrecto (Thomas Mann / Ma Jian)
  y lo corregí.
- **Referencia:** la IA falló en homónimos famosos y seudónimos (Richard Ford, Clarín…). La
  referencia válida es mi revisión, no el acuerdo entre modelos.
- **Holdout:** evaluado una sola vez, al final.

## Límites

- 30/30 en el holdout es optimista: n pequeño, sin ambiguos ni `not_found`.
- Las listas fijas de `config.py` salen de esta semilla.