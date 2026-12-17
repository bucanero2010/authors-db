"""Deterministic exports: authors.csv, authors.jsonl and review_queue.csv."""

from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path

from authors_db import config

AUTHOR_CSV_COLUMNS = (
    "author_id qid source entity_type name_es name_en description gender birth_date "
    "birth_precision birth_year birth_calendar birth_conflict death_date death_precision "
    "death_year death_calendar death_conflict wikipedia_es wikipedia_en sitelinks viaf isni "
    "openlibrary_id bne_id source_revision retrieved_at"
).split()

REVIEW_COLUMNS = (
    "seed_id part_no raw_name rank source qid label description birth_year death_year "
    "sitelinks eligible reject_reason chosen_qid"
).split()


def _rows(conn: sqlite3.Connection, sql: str, *args) -> list[sqlite3.Row]:
    return conn.execute(sql, args).fetchall()


def _children(conn: sqlite3.Connection) -> dict[str, dict[str, list]]:
    """Per-author multi-valued data keyed by author_id."""
    out: dict[str, dict[str, list]] = {}

    def add(author_id: str, key: str, value) -> None:
        out.setdefault(author_id, {}).setdefault(key, []).append(value)

    for r in _rows(conn, "SELECT * FROM author_citizenships ORDER BY author_id, country_qid"):
        add(r["author_id"], "citizenships", {"qid": r["country_qid"], "label": r["label"]})
    for r in _rows(conn, "SELECT * FROM author_languages ORDER BY author_id, lang_qid"):
        add(r["author_id"], "languages", {"qid": r["lang_qid"], "label": r["label"]})
    for r in _rows(conn, "SELECT * FROM author_pseudonyms ORDER BY author_id, pseudonym"):
        add(r["author_id"], "pseudonyms", r["pseudonym"])
    for r in _rows(
        conn,
        "SELECT a.author_id, s.raw_name FROM resolutions r JOIN authors a ON a.author_id ="
        " r.author_id JOIN seed_names s ON s.seed_id = r.seed_id WHERE r.status = 'matched'"
        " ORDER BY a.author_id, s.seed_id",
    ):
        if r["raw_name"] not in out.get(r["author_id"], {}).get("seed_names", []):
            add(r["author_id"], "seed_names", r["raw_name"])
    if _table_exists(conn, "author_notable_works"):
        for r in _rows(
            conn, "SELECT * FROM author_notable_works ORDER BY author_id, rank, work_qid"
        ):
            add(
                r["author_id"],
                "works",
                {"qid": r["work_qid"], "title_es": r["title_es"], "title_en": r["title_en"]},
            )
    return out


def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    return bool(
        conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
        ).fetchone()
    )


def _confirmed(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return _rows(conn, "SELECT * FROM authors WHERE confirmed = 1 ORDER BY author_id")


def export_authors_csv(conn: sqlite3.Connection, path: Path) -> int:
    children = _children(conn)
    columns = [*AUTHOR_CSV_COLUMNS, "citizenships", "languages", "pseudonyms", "seed_names"]
    rows = _confirmed(conn)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(columns)
        for row in rows:
            extra = children.get(row["author_id"], {})
            writer.writerow(
                [row[c] for c in AUTHOR_CSV_COLUMNS]
                + [
                    "|".join(str(x["label"] or x["qid"]) for x in extra.get("citizenships", [])),
                    "|".join(str(x["label"] or x["qid"]) for x in extra.get("languages", [])),
                    "|".join(extra.get("pseudonyms", [])),
                    "|".join(extra.get("seed_names", [])),
                ]
            )
    return len(rows)


def export_authors_jsonl(conn: sqlite3.Connection, path: Path) -> int:
    children = _children(conn)
    rows = _confirmed(conn)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        for row in rows:
            extra = children.get(row["author_id"], {})
            doc = {
                "author_id": row["author_id"],
                "qid": row["qid"],
                "source": row["source"],
                "entity_type": row["entity_type"],
                "name": {"es": row["name_es"], "en": row["name_en"]},
                "description": row["description"],
                "gender": row["gender"],
                "birth": {
                    "date": row["birth_date"],
                    "precision": row["birth_precision"],
                    "year": row["birth_year"],
                    "calendar": row["birth_calendar"],
                    "conflict": bool(row["birth_conflict"]),
                },
                "death": {
                    "date": row["death_date"],
                    "precision": row["death_precision"],
                    "year": row["death_year"],
                    "calendar": row["death_calendar"],
                    "conflict": bool(row["death_conflict"]),
                },
                "citizenships": extra.get("citizenships", []),
                "languages": extra.get("languages", []),
                "pseudonyms": extra.get("pseudonyms", []),
                "ids": {
                    "viaf": row["viaf"],
                    "isni": row["isni"],
                    "openlibrary": row["openlibrary_id"],
                    "bne": row["bne_id"],
                },
                "wikipedia": {"es": row["wikipedia_es"], "en": row["wikipedia_en"]},
                "sitelinks": row["sitelinks"],
                "source_revision": row["source_revision"],
                "retrieved_at": row["retrieved_at"],
                "seed_names": extra.get("seed_names", []),
            }
            if "works" in extra:
                doc["works"] = extra["works"]
            handle.write(json.dumps(doc, ensure_ascii=False, sort_keys=True) + "\n")
    return len(rows)


def export_review_queue(conn: sqlite3.Connection, path: Path) -> int:
    rows = _rows(
        conn,
        "SELECT q.seed_id, q.part_no, q.raw_name, q.rank, q.candidate_source AS source, q.qid,"
        " q.label, q.description, q.birth_year, q.death_year, q.sitelinks, q.eligible,"
        " q.reject_reason FROM v_review_queue q ORDER BY q.seed_id, q.part_no, q.rank",
    )
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(REVIEW_COLUMNS)
        for row in rows:
            writer.writerow([row[c] for c in REVIEW_COLUMNS[:-1]] + [""])
    return len(rows)


def export_all(conn: sqlite3.Connection, out_dir: Path = config.OUTPUT_DIR) -> dict[str, int]:
    out_dir.mkdir(parents=True, exist_ok=True)
    return {
        "authors_csv": export_authors_csv(conn, out_dir / "authors.csv"),
        "authors_jsonl": export_authors_jsonl(conn, out_dir / "authors.jsonl"),
        "review_queue_rows": export_review_queue(conn, out_dir / "review_queue.csv"),
    }
