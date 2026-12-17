import json
import sqlite3

import pytest

from authors_db import chain, report, seed
from authors_db.store import Store, build_records

NAMES = ["Tom Wolfe", "Thomas Wolfe", "Michael Jackson", "John Gardner",
         "Tomás Ibarrola Sáenz", "Anónimo", "Tom Wolfe"]  # fmt: skip


@pytest.fixture
def conn(wikidata, tmp_path):
    rows = [seed.parse_name(i, n) for i, n in enumerate(NAMES, start=1)]
    resolutions = [r for row in rows for r in chain.resolve_row(row, [wikidata])]
    store = Store(tmp_path / "t.db")
    store.save(rows, resolutions, build_records(resolutions, lambda q: None))
    store.record_run(
        "abc123", {"http": {"www.wikidata.org": {"requests": 5, "cached": 2}}}, "0.1.0"
    )
    yield store.conn
    store.close()


def test_wilson_interval():
    low, high = report.wilson(58, 60)
    assert 0.88 < low < 0.89 and 0.99 < high <= 1.0
    assert report.wilson(0, 0) is None
    low, high = report.wilson(10, 10)
    assert high == 1.0 and low < 0.75


def test_sections_collected(conn, tmp_path):
    m = report.collect(conn, tmp_path / "missing_gold.csv")
    assert m["traceability"]["seed_names"] == 7
    assert m["traceability"]["seeds_without_resolution"] == 0
    assert m["coverage"]["by_status"]["matched"] == 3
    assert m["coverage"]["ambiguous"] == 2
    assert m["coverage"]["not_found"] == 1
    assert m["coverage"]["not_found_rows"][0]["raw_name"] == "Tomás Ibarrola Sáenz"
    assert m["candidates"]["automatic_matches_with_non_eligible"] == 0
    assert m["candidates"]["ambiguous_valid_pct"] == 1.0
    assert m["precision"]["status"] == "pending"
    assert m["duplicates"]["author_groups"] == 1
    assert m["provenance"]["git_sha"] == "abc123"
    assert m["provenance"]["http_last_run"]["www.wikidata.org"]["requests"] == 5
    json.dumps(m)  # serializable


def test_precision_against_gold(conn, tmp_path):
    gold = tmp_path / "gold.csv"
    gold.write_text(
        "seed_id,raw_name,expected_qid_or_status\n"
        "1,Tom Wolfe,Q216195\n"
        "2,Thomas Wolfe,Q216195\n"  # deliberately wrong
        "3,Michael Jackson,ambiguous\n"
        "5,Tomás Ibarrola Sáenz,not_found\n",
        encoding="utf-8",
    )
    result = report.precision(conn, gold)
    assert result["status"] == "evaluated"
    assert result["global"]["n"] == 4 and result["global"]["correct"] == 3
    assert result["matched_high_medium"]["n"] == 2
    assert result["ambiguous_recall"]["precision"] == 1.0


def test_render_has_nine_sections(conn, tmp_path):
    text = report.render(report.collect(conn, tmp_path / "none.csv"))
    for n in range(1, 10):
        assert f"## {n}. " in text
    assert "Pendiente" in text


def test_threshold_checks(conn, tmp_path):
    m = report.collect(conn, tmp_path / "none.csv")
    checks = {c["check"]: c for c in m["thresholds"]}
    assert checks["0 coincidencias automaticas con no elegibles"]["ok"] is True
    assert checks["Precision matched alta/media >= 95 %"]["ok"] is None


def test_report_runs_on_sqlite_row_factory(conn):
    assert isinstance(conn, sqlite3.Connection)


def test_conflict_examples_list_values_ranks_and_precision(conn):
    conn.execute(
        "UPDATE authors SET birth_conflict = 1 WHERE qid = 'Q216195'",
    )
    conn.execute(
        "INSERT OR REPLACE INTO author_facts VALUES ('wd:Q216195', 'P569', '+1931-03-02', 11,"
        " 'normal', 'gregorian', 'wikidata', NULL)"
    )
    examples = report.conflict_examples(conn)["birth"]
    assert [e["author_id"] for e in examples] == ["wd:Q216195"]
    assert {v["value"] for v in examples[0]["values"]} >= {"+1931-03-02"}
    assert all({"rank", "precision"} <= v.keys() for v in examples[0]["values"])


def test_run_changes_and_diff(conn, tmp_path):
    store = Store.__new__(Store)
    store.conn = conn
    previous = {(1, 0): ("not_found", None, "Tom Wolfe"), (2, 0): ("matched", "wd:Q314256", "x")}
    changes = store.diff_against(previous)
    changed = {c[0] for c in changes}
    assert 1 in changed and 2 not in changed  # Tom Wolfe changed; Thomas Wolfe did not
    run_id = store.record_run("sha", {}, "0.1.0")
    store.record_changes(run_id, changes)
    result = report.run_changes(conn)
    assert result["run_id"] == run_id
    assert result["by_transition"]["not_found -> matched"] == 1
    assert "10. Cambios" in report.render(report.collect(conn, tmp_path / "none.csv"))


def test_snapshot_reads_an_older_database(tmp_path):
    import sqlite3

    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.executescript(
        "CREATE TABLE seed_names (seed_id INTEGER, raw_name TEXT);"
        "CREATE TABLE resolutions (seed_id INTEGER, part_no INTEGER, status TEXT, author_id TEXT);"
        "INSERT INTO seed_names VALUES (1, 'A');"
        "INSERT INTO resolutions VALUES (1, 0, 'matched', 'wd:Q1');"
    )
    old.commit()
    old.close()
    assert Store.snapshot(path) == {(1, 0): ("matched", "wd:Q1", "A")}
    assert Store.snapshot(tmp_path / "missing.db") == {}


def test_automatic_and_corrected_coverage_are_reported_separately(conn, tmp_path):
    conn.execute("UPDATE resolutions SET rules_status = 'ambiguous' WHERE seed_id = 1")
    cov = report.coverage(conn)
    assert cov["automatic"]["by_status"]["ambiguous"] == cov["by_status"]["ambiguous"] + 1
    assert cov["automatic"]["coverage"] < cov["corrected"]["coverage"]
