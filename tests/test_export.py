import csv
import hashlib
import json

import pytest

from authors_db import chain, export, seed
from authors_db.store import Store, build_records

NAMES = ["Tom Wolfe", "Thomas Wolfe", "Michael Jackson", "John Gardner", "John Williams", "Anónimo"]


@pytest.fixture
def conn(wikidata, tmp_path):
    rows = [seed.parse_name(i, n) for i, n in enumerate(NAMES, start=1)]
    resolutions = [r for row in rows for r in chain.resolve_row(row, [wikidata])]
    store = Store(tmp_path / "t.db")
    store.save(rows, resolutions, build_records(resolutions, lambda q: None))
    yield store.conn
    store.close()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_exports_contain_only_confirmed(conn, tmp_path):
    counts = export.export_all(conn, tmp_path)
    assert counts["authors_csv"] == counts["authors_jsonl"] == 2
    with open(tmp_path / "authors.csv", encoding="utf-8", newline="") as handle:
        qids = [row["qid"] for row in csv.DictReader(handle)]
    assert qids == ["Q216195", "Q314256"]
    docs = [json.loads(x) for x in (tmp_path / "authors.jsonl").read_text("utf-8").splitlines()]
    assert [d["qid"] for d in docs] == ["Q216195", "Q314256"]
    assert docs[0]["seed_names"] == ["Tom Wolfe"]
    assert docs[0]["birth"]["year"] == 1930


def test_review_queue_has_candidates_and_empty_choice(conn, tmp_path):
    export.export_all(conn, tmp_path)
    with open(tmp_path / "review_queue.csv", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert {r["raw_name"] for r in rows} == {"Michael Jackson", "John Gardner", "John Williams"}
    assert all(r["chosen_qid"] == "" for r in rows)
    by_qid = {r["qid"]: r for r in rows}
    assert by_qid["Q2831"]["eligible"] == "0"
    assert by_qid["Q167877"]["eligible"] == "1"


def test_exports_are_deterministic(conn, tmp_path):
    first, second = tmp_path / "a", tmp_path / "b"
    export.export_all(conn, first)
    export.export_all(conn, second)
    for name in ("authors.csv", "authors.jsonl", "review_queue.csv"):
        assert digest(first / name) == digest(second / name)
