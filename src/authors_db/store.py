"""SQLite persistence: schema, candidate enrichment and an idempotent full write."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from pathlib import Path

from authors_db import config
from authors_db.chain import Resolution
from authors_db.decide import AMBIGUOUS, MATCHED
from authors_db.extract import AuthorRecord, extract_author
from authors_db.seed import SeedName

AUTHOR_PREFIX = {"wikidata": "wd:", "openlibrary": "ol:"}

AUTHOR_COLUMNS = (
    "author_id qid source confirmed entity_type name_es name_en description gender "
    "birth_date birth_precision birth_year birth_calendar death_date death_precision "
    "death_year death_calendar birth_conflict death_conflict wikipedia_es wikipedia_en "
    "sitelinks viaf isni openlibrary_id bne_id source_revision retrieved_at"
).split()


def author_id_of(source: str, external_id: str) -> str:
    return f"{AUTHOR_PREFIX.get(source, source + ':')}{external_id}"


def enrichment_targets(resolutions: Iterable[Resolution]) -> dict[str, tuple[object, bool]]:
    """author_id -> (candidate, confirmed). Matched authors are confirmed; the best eligible
    candidates of each ambiguous row are enriched with confirmed=0. Non-eligible candidates
    are never enriched."""
    targets: dict[str, tuple[object, bool]] = {}
    for res in resolutions:
        decision = res.decision
        if decision.status == MATCHED and decision.selected is not None:
            cand = decision.selected
            targets[author_id_of(cand.source, cand.external_id)] = (cand, True)
    for res in resolutions:
        decision = res.decision
        if decision.status == AMBIGUOUS:
            eligible = [c for c in decision.candidates if c.eligible]
            for cand in eligible[: config.ENRICH_PER_AMBIGUOUS]:
                targets.setdefault(author_id_of(cand.source, cand.external_id), (cand, False))
    return targets


def build_records(
    resolutions: list[Resolution],
    label_of: Callable[[str], str | None],
    titles_of: Callable | None = None,
) -> dict[str, tuple[AuthorRecord, bool]]:
    records = {}
    for author_id, (cand, confirmed) in enrichment_targets(resolutions).items():
        if cand.source != "wikidata":
            continue
        record = extract_author(cand.entity, label_of, titles_of if confirmed else None)
        if not confirmed:
            record.works = []
        records[author_id] = (record, confirmed)
    return records


class Store:
    def __init__(self, path: Path | str = config.DB_PATH) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self._migrate()
        self.conn.executescript(config.SCHEMA_PATH.read_text(encoding="utf-8"))

    def _migrate(self) -> None:
        """Databases from an older schema are rebuilt: derived tables are dropped (the run
        history in `runs` is kept) and recreated by the schema script."""
        columns = {r["name"] for r in self.conn.execute("PRAGMA table_info(resolutions)")}
        if columns and not {"n_eligible_found", "reason_detail", "rules_status"} <= columns:
            for view in ("v_seed_enriched", "v_review_queue"):
                self.conn.execute(f"DROP VIEW IF EXISTS {view}")
            for table in (
                "resolution_candidates", "resolutions", "author_notable_works", "author_facts",
                "author_pseudonyms",
                "author_languages", "author_citizenships", "authors", "seed_names",
            ):  # fmt: skip
                self.conn.execute(f"DROP TABLE IF EXISTS {table}")
            self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def save(
        self,
        seeds: list[SeedName],
        resolutions: list[Resolution],
        records: dict[str, tuple[AuthorRecord, bool]],
        pipeline_version: str = config.PIPELINE_VERSION,
    ) -> None:
        """Replace the derived tables in one transaction (same input, same database)."""
        conn = self.conn
        with conn:
            for table in (
                "resolution_candidates",
                "resolutions",
                "author_notable_works",
                "author_facts",
                "author_pseudonyms",
                "author_languages",
                "author_citizenships",
                "authors",
                "seed_names",
            ):
                conn.execute(f"DELETE FROM {table}")  # noqa: S608 (fixed table names)
            conn.executemany(
                "INSERT INTO seed_names VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (s.seed_id, s.raw_name, s.normalized_name, s.name_key, s.seed_class,
                     s.hint_years_text)
                    for s in seeds
                ],
            )  # fmt: skip
            self._insert_authors(records)
            self._insert_resolutions(resolutions, pipeline_version)

    def _insert_authors(self, records: dict[str, tuple[AuthorRecord, bool]]) -> None:
        conn = self.conn
        placeholders = ", ".join("?" for _ in AUTHOR_COLUMNS)
        for author_id in sorted(records):
            record, confirmed = records[author_id]
            row = {**record.fields, "confirmed": int(confirmed)}
            conn.execute(
                f"INSERT INTO authors ({', '.join(AUTHOR_COLUMNS)}) VALUES ({placeholders})",  # noqa: S608
                [row.get(col) for col in AUTHOR_COLUMNS],
            )
            conn.executemany(
                "INSERT INTO author_citizenships VALUES (?, ?, ?)",
                [(author_id, q, label) for q, label in record.citizenships],
            )
            conn.executemany(
                "INSERT INTO author_languages VALUES (?, ?, ?)",
                [(author_id, q, label) for q, label in record.languages],
            )
            conn.executemany(
                "INSERT INTO author_pseudonyms VALUES (?, ?)",
                [(author_id, p) for p in dict.fromkeys(record.pseudonyms)],
            )
            conn.executemany(
                "INSERT INTO author_notable_works VALUES (?, ?, ?, ?, ?)",
                [(author_id, rank, q, es, en) for rank, (q, es, en) in enumerate(record.works, 1)],
            )
            conn.executemany(
                "INSERT OR IGNORE INTO author_facts VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (author_id, f["property"], f["value"], f["precision"], f["rank"],
                     f["calendar"] or "", f["source"], f["retrieved_at"])
                    for f in record.facts
                ],
            )  # fmt: skip

    def _insert_resolutions(self, resolutions: list[Resolution], pipeline_version: str) -> None:
        conn = self.conn
        for res in sorted(resolutions, key=lambda r: (r.seed_id, r.part_no)):
            d = res.decision
            author_id = None
            if d.status == MATCHED and d.selected is not None:
                author_id = author_id_of(d.selected.source, d.selected.external_id)
            conn.execute(
                "INSERT INTO resolutions (seed_id, part_no, status, author_id, source, match_type,"
                " confidence, decided_by, n_candidates, n_eligible_found, pipeline_version, name,"
                " reason, reason_detail, rules_status)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (res.seed_id, res.part_no, d.status, author_id, d.source, d.match_type,
                 d.confidence, d.decided_by, d.n_candidates, d.n_eligible_found, pipeline_version,
                 res.name,
                 d.reason, d.detail, d.rules_status or d.status),
            )  # fmt: skip
            selected_id = d.selected.external_id if d.selected is not None else None
            for rank, cand in enumerate(d.candidates, start=1):
                conn.execute(
                    "INSERT INTO resolution_candidates VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,"
                    " ?, ?, ?)",
                    (res.seed_id, res.part_no, cand.source,
                     cand.external_id if cand.source == "wikidata" else None, cand.external_id,
                     rank, cand.score, cand.match_type, cand.sitelinks, int(cand.eligible),
                     cand.reject_reason, cand.label, cand.description,
                     int(selected_id is not None and cand.external_id == selected_id)),
                )  # fmt: skip

    @staticmethod
    def snapshot(path: Path | str) -> dict[tuple[int, int], tuple[str, str | None, str]]:
        """(seed_id, part_no) -> (status, author_id, raw_name) of an earlier database."""
        path = Path(path)
        if not path.exists():
            return {}
        conn = sqlite3.connect(path)
        try:
            rows = conn.execute(
                "SELECT r.seed_id, r.part_no, r.status, r.author_id, s.raw_name FROM resolutions r"
                " JOIN seed_names s ON s.seed_id = r.seed_id"
            ).fetchall()
        except sqlite3.DatabaseError:
            return {}
        finally:
            conn.close()
        return {(r[0], r[1]): (r[2], r[3], r[4]) for r in rows}

    def diff_against(self, previous: dict) -> list[tuple]:
        """Rows whose status or author_id differ from a snapshot (new rows count as changes)."""
        changes = []
        for r in self.conn.execute(
            "SELECT r.seed_id, r.part_no, r.status, r.author_id, s.raw_name FROM resolutions r"
            " JOIN seed_names s ON s.seed_id = r.seed_id ORDER BY r.seed_id, r.part_no"
        ):
            old = previous.get((r["seed_id"], r["part_no"]))
            if old is None or (old[0], old[1]) != (r["status"], r["author_id"]):
                changes.append(
                    (r["seed_id"], r["part_no"], r["raw_name"], old[0] if old else None,
                     r["status"], old[1] if old else None, r["author_id"])
                )  # fmt: skip
        return changes

    def record_changes(self, run_id: int, changes: list[tuple]) -> None:
        with self.conn:
            self.conn.executemany(
                "INSERT OR REPLACE INTO run_changes VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [(run_id, *c) for c in changes],
            )

    def record_run(self, git_sha: str | None, metrics: dict, pipeline_version: str) -> int:
        with self.conn:
            cursor = self.conn.execute(
                "INSERT INTO runs (started_at, git_sha, pipeline_version, metrics_json)"
                " VALUES (?, ?, ?, ?)",
                (
                    datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    git_sha,
                    pipeline_version,
                    json.dumps(metrics, sort_keys=True),
                ),
            )
        return cursor.lastrowid
