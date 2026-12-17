"""Quality report (section numbers follow the plan) -> quality_report.md + metrics.json."""

from __future__ import annotations

import csv
import json
import math
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from authors_db import config

PERSON_FILTER = "s.seed_class = 'person'"


def wilson(successes: int, total: int, z: float = 1.96) -> tuple[float, float] | None:
    """Wilson score interval for a proportion (95 % by default)."""
    if total == 0:
        return None
    p = successes / total
    denom = 1 + z**2 / total
    centre = (p + z**2 / (2 * total)) / denom
    half = z * math.sqrt(p * (1 - p) / total + z**2 / (4 * total**2)) / denom
    return round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)


def _one(conn: sqlite3.Connection, sql: str, *args):
    return conn.execute(sql, args).fetchone()[0]


def _pct(part: int, total: int) -> float:
    return round(part / total, 4) if total else 0.0


def _source_key(row: sqlite3.Row) -> str:
    if row["source"] == "override":
        return "override"
    return f"{row['source']}-{row['match_type']}" if row["source"] else "none"


# --- sections -------------------------------------------------------------------------------


def traceability(conn) -> dict:
    return {
        "seed_names": _one(conn, "SELECT COUNT(*) FROM seed_names"),
        "resolutions": _one(conn, "SELECT COUNT(*) FROM resolutions"),
        "seeds_without_resolution": _one(
            conn,
            "SELECT COUNT(*) FROM seed_names s WHERE NOT EXISTS"
            " (SELECT 1 FROM resolutions r WHERE r.seed_id = s.seed_id)",
        ),
        "by_class": {
            r[0]: r[1]
            for r in conn.execute(
                "SELECT seed_class, COUNT(*) FROM seed_names GROUP BY seed_class ORDER BY 1"
            )
        },
        "by_status": {
            r[0]: r[1]
            for r in conn.execute(
                "SELECT status, COUNT(*) FROM resolutions GROUP BY status ORDER BY 1"
            )
        },
    }


def coverage(conn) -> dict:
    base = "FROM resolutions r JOIN seed_names s ON s.seed_id = r.seed_id WHERE " + PERSON_FILTER
    total = _one(conn, f"SELECT COUNT(*) {base}")
    by_status = {
        r[0]: r[1] for r in conn.execute(f"SELECT r.status, COUNT(*) {base} GROUP BY 1 ORDER BY 1")
    }
    by_source: dict[str, int] = {}
    for row in conn.execute(
        f"SELECT r.source, r.match_type FROM resolutions r JOIN seed_names s ON s.seed_id ="
        f" r.seed_id WHERE {PERSON_FILTER} AND r.status = 'matched' ORDER BY 1, 2"
    ):
        key = _source_key(row)
        by_source[key] = by_source.get(key, 0) + 1
    matched = by_status.get("matched", 0)
    automatic = {
        r[0]: r[1]
        for r in conn.execute(f"SELECT r.rules_status, COUNT(*) {base} GROUP BY 1 ORDER BY 1")
    }
    wikidata_only = sum(v for k, v in by_source.items() if k.startswith("wikidata-"))
    secondary = sum(v for k, v in by_source.items() if k.startswith(("openlibrary", "viaf")))
    not_found = [
        {"seed_id": r[0], "raw_name": r[1], "normalized_name": r[2]}
        for r in conn.execute(
            f"SELECT s.seed_id, s.raw_name, s.normalized_name {base} AND r.status = 'not_found'"
            " ORDER BY s.seed_id"
        )
    ]
    multi = {
        r[0]: r[1]
        for r in conn.execute(
            "SELECT r.status, COUNT(*) FROM resolutions r JOIN seed_names s ON s.seed_id ="
            " r.seed_id WHERE s.seed_class = 'multi_author' GROUP BY 1 ORDER BY 1"
        )
    }
    return {
        "person_rows": total,
        "by_status": by_status,
        "matched": matched,
        "coverage": _pct(matched, total),
        "coverage_wikidata_only": _pct(wikidata_only, total),
        "automatic": {
            "by_status": automatic,
            "coverage": _pct(automatic.get("matched", 0), total),
            "ambiguous_pct": _pct(automatic.get("ambiguous", 0), total),
            "not_found_pct": _pct(automatic.get("not_found", 0), total),
        },
        "corrected": {
            "coverage": _pct(matched, total),
            "ambiguous_pct": _pct(by_status.get("ambiguous", 0), total),
            "not_found_pct": _pct(by_status.get("not_found", 0), total),
        },
        "by_source": by_source,
        "ambiguous": by_status.get("ambiguous", 0),
        "ambiguous_pct": _pct(by_status.get("ambiguous", 0), total),
        "not_found": len(not_found),
        "not_found_pct": _pct(len(not_found), total),
        "not_found_rows": not_found,
        "secondary_pct": _pct(secondary, total),
        "multi_author_parts_by_status": multi,
    }


def candidates(conn) -> dict:
    total = _one(conn, "SELECT COUNT(*) FROM resolution_candidates")
    rows = _one(conn, "SELECT COUNT(*) FROM resolutions")
    amb = _one(conn, "SELECT COUNT(*) FROM resolutions WHERE status = 'ambiguous'")
    amb_cands = _one(
        conn,
        "SELECT COUNT(*) FROM resolution_candidates c JOIN resolutions r ON r.seed_id ="
        " c.seed_id AND r.part_no = c.part_no WHERE r.status = 'ambiguous'",
    )
    amb_ok = _one(
        conn,
        "SELECT COUNT(*) FROM (SELECT r.seed_id, r.part_no FROM resolutions r JOIN"
        " resolution_candidates c ON c.seed_id = r.seed_id AND c.part_no = r.part_no"
        " WHERE r.status = 'ambiguous' GROUP BY 1, 2 HAVING COUNT(*) >= 2 AND SUM(c.eligible) >= 1 AND SUM(c.is_selected) = 0)",
    )
    return {
        "total_rows": total,
        "mean_per_resolution": round(total / rows, 2) if rows else 0.0,
        "mean_per_ambiguous": round(amb_cands / amb, 2) if amb else 0.0,
        "ambiguous_valid": amb_ok,
        "ambiguous_valid_pct": _pct(amb_ok, amb) if amb else 1.0,
        "rejected_by_reason": {
            (r[0] or "none"): r[1]
            for r in conn.execute(
                "SELECT reject_reason, COUNT(*) FROM resolution_candidates WHERE eligible = 0"
                " GROUP BY 1 ORDER BY 1"
            )
        },
        "authors_unconfirmed": _one(conn, "SELECT COUNT(*) FROM authors WHERE confirmed = 0"),
        "authors_confirmed": _one(conn, "SELECT COUNT(*) FROM authors WHERE confirmed = 1"),
        "automatic_matches_with_non_eligible": _one(
            conn,
            "SELECT COUNT(*) FROM resolutions r JOIN resolution_candidates c ON c.seed_id ="
            " r.seed_id AND c.part_no = r.part_no AND c.is_selected = 1 WHERE r.status ="
            " 'matched' AND r.decided_by = 'rules' AND c.eligible = 0",
        ),
    }


def precision(conn, gold_path: Path = config.GOLD_PATH) -> dict:
    """Compare resolutions with the validated gold sample; pending when there is none."""
    if not gold_path.exists():
        return {"status": "pending", "note": "no validated gold sample yet"}
    with open(gold_path, encoding="utf-8-sig", newline="") as handle:
        gold = list(csv.DictReader(handle))
    outcomes = []
    for row in gold:
        res = conn.execute(
            "SELECT r.status, r.source, r.confidence, a.qid FROM resolutions r LEFT JOIN authors"
            " a ON a.author_id = r.author_id WHERE r.seed_id = ? AND r.part_no = 0",
            (int(row["seed_id"]),),
        ).fetchone()
        if "expected_qid_or_status" in row:
            expected = row["expected_qid_or_status"].strip()
        else:
            expected = (row["expected_qid"] or row["expected_status"]).strip()
        predicted = (res["qid"] if res["status"] == "matched" else res["status"]) if res else None
        outcomes.append(
            {
                "expected": expected,
                "predicted": predicted,
                "status": res["status"] if res else None,
                "source": res["source"] if res else None,
                "confidence": res["confidence"] if res else None,
                "correct": expected == predicted,
                "split": (row.get("split") or "").strip(),
            }
        )

    def stat(items: list[dict]) -> dict:
        ok = sum(o["correct"] for o in items)
        return {"n": len(items), "correct": ok,
                "precision": _pct(ok, len(items)) if items else None,
                "wilson95": wilson(ok, len(items))}  # fmt: skip

    by_split = {n: [o for o in outcomes if o["split"] == n] for n in ("holdout", "dev")}
    if by_split["holdout"]:
        # headline figures come from the holdout (not used to tune rules); dev is reported apart
        outcomes = by_split["holdout"]
    matched = [o for o in outcomes if o["status"] == "matched"]
    hi_med = [o for o in matched if o["confidence"] in ("high", "medium")]
    expected_amb = [o for o in outcomes if o["expected"] == "ambiguous"]
    return {
        "status": "evaluated",
        "gold_rows": len(gold),
        "global": stat(outcomes),
        "matched_high_medium": stat(hi_med),
        "by_source": {s: stat([o for o in matched if o["source"] == s])
                      for s in sorted({o["source"] for o in matched})},
        "by_confidence": {c: stat([o for o in matched if o["confidence"] == c])
                          for c in sorted({o["confidence"] for o in matched})},
        "ambiguous_recall": stat([{**o, "correct": o["status"] == "ambiguous"} for o in expected_amb]),
        "dev": stat(by_split["dev"]) if by_split["dev"] else None,
        "headline_split": "holdout" if by_split["holdout"] else "all",
    }  # fmt: skip


def overrides(conn) -> dict:
    last = conn.execute("SELECT metrics_json FROM runs ORDER BY run_id DESC LIMIT 1").fetchone()
    run_metrics = json.loads(last[0]) if last else {}
    by_status_all = {
        r[0]: r[1]
        for r in conn.execute("SELECT status, COUNT(*) FROM resolutions GROUP BY 1 ORDER BY 1")
    }
    by_status_rules = {
        r[0]: r[1]
        for r in conn.execute(
            "SELECT rules_status, COUNT(*) FROM resolutions GROUP BY 1 ORDER BY 1"
        )
    }
    return {
        "applied": run_metrics.get("overrides_applied", {}),
        "stale": run_metrics.get("overrides_stale", []),
        "rows_decided_by_override": _one(
            conn, "SELECT COUNT(*) FROM resolutions WHERE decided_by = 'override'"
        ),
        "status_automatic_only": by_status_rules,
        "status_with_overrides": by_status_all,
    }


PERSONS = "confirmed = 1 AND COALESCE(entity_type, '') <> 'organization'"  # person fields only
COMPLETENESS_FIELDS = (
    "name_es name_en description gender birth_year death_year wikipedia_es wikipedia_en viaf "
    "isni openlibrary_id bne_id"
).split()


def completeness(conn) -> dict:
    total = _one(conn, f"SELECT COUNT(*) FROM authors WHERE {PERSONS}")
    fields = {
        f: _pct(
            _one(conn, f"SELECT COUNT(*) FROM authors WHERE {PERSONS} AND {f} IS NOT NULL"),
            total,
        )  # noqa: S608
        for f in COMPLETENESS_FIELDS
    }
    for table, key in (("author_citizenships", "citizenship"), ("author_languages", "language"),
                       ("author_pseudonyms", "pseudonym")):  # fmt: skip
        count = _one(
            conn,
            f"SELECT COUNT(DISTINCT a.author_id) FROM authors a JOIN {table} t ON t.author_id ="  # noqa: S608
            " a.author_id WHERE a.confirmed = 1 AND COALESCE(a.entity_type, '') <> 'organization'",
        )
        fields[key] = _pct(count, total)
    has_works = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE name = 'author_notable_works'"
    ).fetchone()
    if has_works:
        fields["notable_work"] = _pct(
            _one(
                conn,
                "SELECT COUNT(DISTINCT w.author_id) FROM author_notable_works w JOIN authors a"
                " ON a.author_id = w.author_id WHERE a.confirmed = 1"
                " AND COALESCE(a.entity_type, '') <> 'organization'",
            ),
            total,
        )
    return {"confirmed_authors": total, "fields": fields}


def duplicates(conn) -> dict:
    groups = conn.execute(
        "SELECT author_id, COUNT(*) AS n FROM resolutions WHERE status = 'matched'"
        " GROUP BY author_id HAVING n > 1 ORDER BY n DESC, author_id"
    ).fetchall()
    split = conn.execute(
        "SELECT s.name_key, GROUP_CONCAT(DISTINCT r.author_id) FROM resolutions r JOIN"
        " seed_names s ON s.seed_id = r.seed_id WHERE r.status = 'matched' AND r.part_no = 0 GROUP BY s.name_key"
        " HAVING COUNT(DISTINCT r.author_id) > 1 ORDER BY 1"
    ).fetchall()
    return {
        "author_groups": len(groups),
        "rows_in_groups": sum(g["n"] for g in groups),
        "largest": [{"author_id": g["author_id"], "rows": g["n"]} for g in groups[:10]],
        "name_keys_with_several_authors": [{"name_key": s[0], "authors": s[1]} for s in split],
    }


def consistency(conn, today_year: int | None = None) -> dict:
    year = today_year or datetime.now(UTC).year
    confirmed = "FROM authors WHERE confirmed = 1"
    return {
        "death_before_birth": _one(
            conn,
            f"SELECT COUNT(*) {confirmed} AND death_year < birth_year",  # noqa: S608
        ),
        "lifespan_over_limit": _one(
            conn,
            f"SELECT COUNT(*) {confirmed} AND birth_precision >= 9 AND death_precision >= 9"  # noqa: S608
            f" AND death_year - birth_year > {config.MAX_LIFESPAN_YEARS}",
        ),
        "future_dates": _one(
            conn,
            f"SELECT COUNT(*) {confirmed} AND (birth_year > {year} OR death_year > {year})",  # noqa: S608
        ),
        "birth_conflicts": _one(conn, f"SELECT COUNT(*) {confirmed} AND birth_conflict = 1"),  # noqa: S608
        "death_conflicts": _one(conn, f"SELECT COUNT(*) {confirmed} AND death_conflict = 1"),  # noqa: S608
    }


def conflict_examples(conn, limit: int = 10) -> dict:
    """Authors whose birth/death values disagree, with every stored value, rank and precision."""
    out = {}
    for kind, prop in (("birth", "P569"), ("death", "P570")):
        examples = []
        for row in conn.execute(
            f"SELECT author_id, COALESCE(name_en, name_es) AS name FROM authors"  # noqa: S608
            f" WHERE confirmed = 1 AND {kind}_conflict = 1 ORDER BY author_id LIMIT ?",
            (limit,),
        ):
            values = [
                {"value": v[0], "rank": v[1], "precision": v[2], "calendar": v[3]}
                for v in conn.execute(
                    "SELECT value, rank, precision, calendar FROM author_facts WHERE author_id = ?"
                    " AND property = ? ORDER BY value",
                    (row["author_id"], prop),
                )
            ]
            examples.append({"author_id": row["author_id"], "name": row["name"], "values": values})
        out[kind] = examples
    return out


def run_changes(conn) -> dict:
    """Rows whose status or author_id changed in the latest run that changed anything."""
    last = conn.execute("SELECT MAX(run_id) FROM run_changes").fetchone()[0]
    if last is None:
        return {"run_id": None, "changes": [], "by_transition": {}}
    rows = [
        dict(r)
        for r in conn.execute(
            "SELECT seed_id, part_no, raw_name, old_status, new_status, old_author_id,"
            " new_author_id FROM run_changes WHERE run_id = ? ORDER BY seed_id, part_no",
            (last,),
        )
    ]
    transitions: dict[str, int] = {}
    for r in rows:
        key = f"{r['old_status']} -> {r['new_status']}"
        transitions[key] = transitions.get(key, 0) + 1
    return {"run_id": last, "changes": rows, "by_transition": dict(sorted(transitions.items()))}


def provenance(conn) -> dict:
    last = conn.execute("SELECT * FROM runs ORDER BY run_id DESC LIMIT 1").fetchone()
    metrics = json.loads(last["metrics_json"]) if last else {}
    span = conn.execute("SELECT MIN(retrieved_at), MAX(retrieved_at) FROM authors").fetchone()
    cold = {}
    for row in conn.execute("SELECT metrics_json FROM runs ORDER BY run_id"):
        http = json.loads(row[0]).get("http", {})
        if sum(v["requests"] for v in http.values()) > sum(v["requests"] for v in cold.values()):
            cold = http
    return {
        "http_cold_run": cold,
        "git_sha": last["git_sha"] if last else None,
        "pipeline_version": last["pipeline_version"] if last else None,
        "retrieved_at_min": span[0],
        "retrieved_at_max": span[1],
        "http_last_run": metrics.get("http", {}),
        "runs": _one(conn, "SELECT COUNT(*) FROM runs"),
    }


def thresholds(m: dict) -> list[dict]:
    t = config.THRESHOLDS
    cov, cand, prec = m["coverage"], m["candidates"], m["precision"]
    auto = cov["automatic"]
    checks = [
        ("Cobertura automatica con Wikidata sola >= 90 %", auto["coverage"],
         auto["coverage"] >= t["wikidata_coverage_min"] and cov["secondary_pct"] == 0),
        ("Ambiguos automaticos <= 5 %", auto["ambiguous_pct"],
         auto["ambiguous_pct"] <= t["ambiguous_max"]),
        ("No encontrados automaticos <= 3 %", auto["not_found_pct"],
         auto["not_found_pct"] <= t["not_found_max"]),
        ("100 % de ambiguos con >= 2 candidatos, >= 1 elegible y ninguno seleccionado",
         cand["ambiguous_valid_pct"], cand["ambiguous_valid_pct"] == 1.0),
        ("0 coincidencias automaticas con no elegibles",
         cand["automatic_matches_with_non_eligible"],
         cand["automatic_matches_with_non_eligible"] == 0),
        ("Fuentes secundarias <= 2 %", cov["secondary_pct"],
         cov["secondary_pct"] <= t["secondary_sources_max"]),
    ]  # fmt: skip
    if prec["status"] == "evaluated":
        value = prec["matched_high_medium"]["precision"]
        checks.append(("Precision matched alta/media >= 95 %", value, value >= t["precision_min"]))
    else:
        checks.append(("Precision matched alta/media >= 95 %", None, None))
    return [{"check": c, "value": v, "ok": ok} for c, v, ok in checks]


def collect(conn: sqlite3.Connection, gold_path: Path = config.GOLD_PATH) -> dict:
    metrics = {
        "traceability": traceability(conn),
        "coverage": coverage(conn),
        "candidates": candidates(conn),
        "precision": precision(conn, gold_path),
        "overrides": overrides(conn),
        "completeness": completeness(conn),
        "duplicates": duplicates(conn),
        "consistency": consistency(conn),
        "conflict_examples": conflict_examples(conn),
        "run_changes": run_changes(conn),
        "provenance": provenance(conn),
    }
    metrics["thresholds"] = thresholds(metrics)
    return metrics


# --- rendering ------------------------------------------------------------------------------


def _p(x) -> str:
    return "n/d" if x is None else f"{x * 100:.1f} %"


def _table(headers: list[str], rows: list[list]) -> list[str]:
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return out + [""]


def render(m: dict) -> str:
    t, c, k, p = m["traceability"], m["coverage"], m["candidates"], m["precision"]
    lines = ["# Informe de calidad", "",
             "Generado por `python -m authors_db report` a partir de `data/output/authors.db`.", ""]  # fmt: skip

    lines += ["## Umbrales", ""]
    lines += _table(
        ["Comprobacion", "Valor", "Resultado"],
        [
            [
                x["check"],
                _p(x["value"])
                if isinstance(x["value"], float) or x["value"] is None
                else x["value"],
                "pendiente" if x["ok"] is None else ("cumple" if x["ok"] else "NO cumple"),
            ]
            for x in m["thresholds"]
        ],
    )

    lines += ["## 1. Trazabilidad", "",
              f"- Filas de la semilla: {t['seed_names']}; resoluciones: {t['resolutions']}; "
              f"semillas sin resolucion: {t['seeds_without_resolution']}.", ""]  # fmt: skip
    lines += _table(["Clase de semilla", "Filas"], [[a, b] for a, b in t["by_class"].items()])
    lines += _table(["Estado", "Resoluciones"], [[a, b] for a, b in t["by_status"].items()])

    lines += ["## 2. Cobertura (filas de clase `person`)", "",
              f"- Filas: {c['person_rows']}; emparejadas: {c['matched']} ({_p(c['coverage'])}); "
              f"solo Wikidata: {_p(c['coverage_wikidata_only'])}.",
              f"- Ambiguos: {c['ambiguous']} ({_p(c['ambiguous_pct'])}); "
              f"no encontrados: {c['not_found']} ({_p(c['not_found_pct'])}).", ""]  # fmt: skip
    lines += _table(["Fuente y tipo de coincidencia", "Filas"],
                    [[a, b] for a, b in c["by_source"].items()])  # fmt: skip
    if c["not_found_rows"]:
        lines += ["No encontrados (la clasificacion se hace en `docs/not_found_triage.md`):", ""]
        lines += [f"- {r['raw_name']!r} (fila {r['seed_id']})" for r in c["not_found_rows"]] + [""]
    if c["multi_author_parts_by_status"]:
        lines += [f"Partes de filas con varios autores: {c['multi_author_parts_by_status']}.", ""]

    lines += ["## 3. Candidatos", "",
              f"- Filas en `resolution_candidates`: {k['total_rows']}; media por resolucion: "
              f"{k['mean_per_resolution']}; media por ambiguo: {k['mean_per_ambiguous']}.",
              f"- Ambiguos con al menos 2 candidatos, 1 elegible y ninguno seleccionado: {_p(k['ambiguous_valid_pct'])}.",
              f"- Candidatos no elegibles por motivo: {k['rejected_by_reason']}.",
              f"- Autores con `confirmed=1`: {k['authors_confirmed']}; con `confirmed=0`: "
              f"{k['authors_unconfirmed']}.", ""]  # fmt: skip

    lines += ["## 4. Precision frente a la muestra de referencia", ""]
    if p["status"] == "pending":
        lines += ["Pendiente: la muestra de referencia aun no esta validada por una persona. "
                  "Hasta entonces no se publica ninguna cifra de precision.", ""]  # fmt: skip
    else:
        rows = [["global", p["global"]], ["matched alta/media", p["matched_high_medium"]],
                ["recall de ambiguos", p["ambiguous_recall"]]]  # fmt: skip
        rows += [[f"fuente {s}", v] for s, v in p["by_source"].items()]
        rows += [[f"confianza {s}", v] for s, v in p["by_confidence"].items()]
        if p.get("dev"):
            rows.append(["dev (casos dificiles, se uso para ajustar reglas)", p["dev"]])
        lines += [f"Las cifras principales usan solo la parte `{p['headline_split']}` de la muestra "
                  "(no se uso para ajustar reglas); `dev` se informa aparte.", ""]
        lines += _table(
            ["Medida", "n", "aciertos", "valor", "IC 95 % (Wilson)"],
            [[n, v["n"], v["correct"], _p(v["precision"]), v["wilson95"]] for n, v in rows],
        )

    a, cr = c["automatic"], c["corrected"]
    lines += ["Cobertura automatica frente a corregida (por overrides):", ""]
    lines += _table(
        ["Medida", "Automatica", "Corregida"],
        [
            ["cobertura", _p(a["coverage"]), _p(cr["coverage"])],
            ["ambiguos", _p(a["ambiguous_pct"]), _p(cr["ambiguous_pct"])],
            ["no encontrados", _p(a["not_found_pct"]), _p(cr["not_found_pct"])],
        ],
    )
    o = m["overrides"]
    lines += ["## 5. Overrides", "",
              f"- Aplicados: {o['applied']}; obsoletos: {len(o['stale'])} {o['stale']}.",
              f"- Filas decididas por override: {o['rows_decided_by_override']}.",
              f"- Estados solo automaticos: {o['status_automatic_only']}.",
              f"- Estados con overrides (corregidos): {o['status_with_overrides']}.", ""]  # fmt: skip

    cp = m["completeness"]
    lines += [f"## 6. Completitud por campo (personas con `confirmed=1`, n={cp['confirmed_authors']})", ""]
    lines += _table(["Campo", "Con valor"], [[a, _p(b)] for a, b in cp["fields"].items()])
    lines += ["Limitacion conocida: la completitud de obras notables (P800) depende de Wikidata y "
              "no se corrige.", ""]  # fmt: skip

    d = m["duplicates"]
    lines += ["## 7. Duplicados", "",
              f"- Grupos de filas con el mismo `author_id`: {d['author_groups']} "
              f"({d['rows_in_groups']} filas).",
              f"- `name_key` que resuelven a autores distintos: "
              f"{len(d['name_keys_with_several_authors'])}.", ""]  # fmt: skip
    lines += [f"  - {x['author_id']}: {x['rows']} filas" for x in d["largest"]] + [""]
    lines += [f"  - {x['name_key']}: {x['authors']}" for x in d["name_keys_with_several_authors"]]
    lines += [""]

    s = m["consistency"]
    lines += ["## 8. Consistencia", ""]
    lines += _table(["Comprobacion", "Casos"], [[a, b] for a, b in s.items()])

    lines += ["Ejemplos de conflictos de fecha (todos los valores no descartados):", ""]
    for kind, items in m["conflict_examples"].items():
        lines += [
            f"- Conflictos de {kind}: {s['birth_conflicts' if kind == 'birth' else 'death_conflicts']}"
        ]
        for item in items:
            values = "; ".join(
                f"{x['value']} (rank {x['rank']}, precision {x['precision']}, {x['calendar'] or '-'})"
                for x in item["values"]
            )
            lines += [f"  - {item['name']} ({item['author_id']}): {values}"]
    lines += [""]

    v = m["provenance"]
    lines += ["## 9. Procedencia", "",
              f"- `git_sha` de la ultima ejecucion: {v['git_sha']}; version: {v['pipeline_version']}.",
              f"- `retrieved_at`: de {v['retrieved_at_min']} a {v['retrieved_at_max']}.",
              f"- Peticiones frente a respuestas cacheadas (ultima ejecucion): {v['http_last_run']}.",
              f"- Ejecucion en frio (la de mas peticiones): {v['http_cold_run']}.", ""]  # fmt: skip
    rc = m["run_changes"]
    lines += ["## 10. Cambios respecto a la ejecucion anterior", ""]
    if rc["run_id"] is None:
        lines += ["No se registraron cambios entre ejecuciones.", ""]
    else:
        lines += [f"Filas cuyo estado o `author_id` cambio (ejecucion {rc['run_id']}): "
                  f"{len(rc['changes'])}. Transiciones: {rc['by_transition']}.", ""]  # fmt: skip
        lines += _table(
            ["seed_id", "nombre", "estado antes", "estado ahora", "author_id antes", "author_id ahora"],
            [
                [r["seed_id"], r["raw_name"], r["old_status"], r["new_status"],
                 r["old_author_id"] or "", r["new_author_id"] or ""]
                for r in rc["changes"]
            ],
        )  # fmt: skip
    return "\n".join(lines)


def write_report(db_path: Path = config.DB_PATH, gold_path: Path = config.GOLD_PATH) -> dict:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    metrics = collect(conn, gold_path)
    conn.close()
    config.METRICS_PATH.write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    config.REPORT_PATH.write_text(render(metrics), encoding="utf-8", newline="\n")
    return metrics
