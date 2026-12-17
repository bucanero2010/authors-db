"""Contract tests over the versioned database in data/output (no network)."""

import csv
import json
import sqlite3

import pytest

from authors_db import config

DB = config.DB_PATH


@pytest.fixture(scope="module")
def conn():
    if not DB.exists():
        pytest.skip("data/output/authors.db not generated")
    connection = sqlite3.connect(DB)
    connection.row_factory = sqlite3.Row
    yield connection
    connection.close()


def scalar(conn, sql, *args):
    return conn.execute(sql, args).fetchone()[0]


def resolve(conn, raw_name):
    return conn.execute(
        "SELECT r.status, r.confidence, r.source, a.qid FROM seed_names s JOIN resolutions r"
        " ON r.seed_id = s.seed_id LEFT JOIN authors a ON a.author_id = r.author_id"
        " WHERE s.raw_name = ? AND r.part_no = 0",
        (raw_name,),
    ).fetchone()


def test_seed_is_fully_traced(conn):
    assert scalar(conn, "SELECT COUNT(*) FROM seed_names") == 650
    assert (
        scalar(
            conn,
            "SELECT COUNT(*) FROM seed_names s WHERE NOT EXISTS"
            " (SELECT 1 FROM resolutions r WHERE r.seed_id = s.seed_id)",
        )
        == 0
    )
    assert (
        scalar(
            conn,
            "SELECT COUNT(*) FROM resolutions WHERE status NOT IN"
            " ('matched','ambiguous','not_found','not_an_author')",
        )
        == 0
    )


def test_matched_has_exactly_one_selected_candidate_equal_to_author(conn):
    bad = conn.execute(
        "SELECT r.seed_id FROM resolutions r LEFT JOIN resolution_candidates c ON"
        " c.seed_id = r.seed_id AND c.part_no = r.part_no AND c.is_selected = 1"
        " WHERE r.status = 'matched' GROUP BY r.seed_id, r.part_no"
        " HAVING COUNT(c.rank) <> 1 OR MAX('wd:' || c.qid) <> MAX(r.author_id)"
    ).fetchall()
    assert bad == []


def test_ambiguous_has_no_selection_two_candidates_and_an_eligible_one(conn):
    rows = conn.execute(
        "SELECT r.seed_id, SUM(c.is_selected) AS sel, SUM(c.eligible) AS elig, COUNT(*) AS n"
        " FROM resolutions r"
        " JOIN resolution_candidates c ON c.seed_id = r.seed_id AND c.part_no = r.part_no"
        " WHERE r.status = 'ambiguous' GROUP BY r.seed_id, r.part_no"
    ).fetchall()
    assert rows
    assert all(r["sel"] == 0 and r["elig"] >= 1 and r["n"] >= 2 for r in rows)


def test_confirmed_iff_matched_and_unconfirmed_are_ambiguous_candidates(conn):
    assert (
        scalar(
            conn,
            "SELECT COUNT(*) FROM authors a WHERE a.confirmed <>"
            " EXISTS (SELECT 1 FROM resolutions r WHERE r.author_id = a.author_id"
            " AND r.status = 'matched')",
        )
        == 0
    )
    assert (
        scalar(
            conn,
            "SELECT COUNT(*) FROM authors a WHERE a.confirmed = 0 AND NOT EXISTS"
            " (SELECT 1 FROM resolution_candidates c JOIN resolutions r ON r.seed_id ="
            " c.seed_id AND r.part_no = c.part_no WHERE c.qid = a.qid AND c.eligible = 1"
            " AND r.status = 'ambiguous')",
        )
        == 0
    )


def test_non_eligible_candidates_are_not_authors(conn):
    assert (
        scalar(
            conn,
            "SELECT COUNT(*) FROM resolution_candidates c JOIN authors a ON a.qid = c.qid"
            " WHERE c.eligible = 0",
        )
        == 0
    )


def test_no_automatic_match_with_non_eligible(conn):
    assert (
        scalar(
            conn,
            "SELECT COUNT(*) FROM resolutions r JOIN resolution_candidates c ON c.seed_id ="
            " r.seed_id AND c.part_no = r.part_no AND c.is_selected = 1"
            " WHERE r.status = 'matched' AND c.eligible = 0",
        )
        == 0
    )


def test_secondary_sources_are_low_and_ambiguous_are_wikidata(conn):
    assert (
        scalar(
            conn,
            "SELECT COUNT(*) FROM resolutions WHERE source IN ('openlibrary','viaf')"
            " AND confidence <> 'low'",
        )
        == 0
    )
    assert (
        scalar(
            conn,
            "SELECT COUNT(*) FROM resolutions WHERE status = 'ambiguous' AND source <> 'wikidata'",
        )
        == 0
    )


def test_works_table_limits_if_present(conn):
    if not scalar(conn, "SELECT COUNT(*) FROM sqlite_master WHERE name = 'author_notable_works'"):
        pytest.skip("optional works table not built")
    assert (
        scalar(
            conn,
            "SELECT MAX(n) FROM (SELECT COUNT(*) n FROM author_notable_works GROUP BY author_id)",
        )
        <= 5
    )
    assert (
        scalar(
            conn,
            "SELECT COUNT(*) FROM author_notable_works w JOIN authors a"
            " ON a.author_id = w.author_id WHERE a.confirmed = 0",
        )
        == 0
    )


def test_exports_contain_only_confirmed(conn):
    confirmed = {r[0] for r in conn.execute("SELECT qid FROM authors WHERE confirmed = 1")}
    with open(config.OUTPUT_DIR / "authors.csv", encoding="utf-8", newline="") as handle:
        assert {row["qid"] for row in csv.DictReader(handle)} == confirmed
    with open(config.OUTPUT_DIR / "authors.jsonl", encoding="utf-8") as handle:
        assert {json.loads(line)["qid"] for line in handle} == confirmed


def test_dates_are_consistent(conn):
    assert (
        scalar(conn, "SELECT COUNT(*) FROM authors WHERE confirmed = 1 AND death_year < birth_year")
        == 0
    )
    assert (
        scalar(
            conn,
            "SELECT COUNT(*) FROM authors WHERE confirmed = 1 AND death_year IS NOT NULL"
            " AND birth_year IS NOT NULL AND death_year - birth_year > 110",
        )
        == 0
    )


@pytest.mark.parametrize(
    ("raw", "qid"),
    [
        ("Ellis Bell", "Q80137"),
        ("J. D. Robb", "Q231356"),
        ("Фёдор Достоевский", "Q991"),
        ("Fiódor Dostoievski", "Q991"),
        ("Lucila Godoy Alcayaga", "Q80871"),
        ("Encarnación Aragoneses", "Q5359012"),
        ("Ellery Queen", "Q586362"),
        ("Tom Wolfe", "Q216195"),
        ("Thomas Wolfe", "Q314256"),
        ("Gabo", "Q5878"),
        ("Clarín", "Q312747"),
        ("Dostoyevsky", "Q991"),
        ("Voltaire", "Q9068"),
        ("Fígaro", "Q298773"),
        ("Sapphire", "Q461075"),
        ("Rosalía", "Q464264"),
        ("H. Bustos Domecq", "Q2632474"),
        ("Thomas Mann", "Q37030"),
        ("Ma Jian", "Q389454"),
        ("S. Y. Agnon", "Q133042"),
        ("Ernesto Che Guevara", "Q5809"),
    ],
)
def test_spot_checks_match(conn, raw, qid):
    row = resolve(conn, raw)
    assert (row["status"], row["qid"]) == ("matched", qid)


def test_distinct_namesakes_stay_distinct(conn):
    dumas = resolve(conn, "Alexandre Dumas")["qid"]
    fils = resolve(conn, "Alexandre Dumas fils")["qid"]
    cela = resolve(conn, "Camilo José Cela")["qid"]
    conde = resolve(conn, "Camilo José Cela Conde")["qid"]
    assert dumas != fils and cela != conde


def test_michael_jackson_and_john_gardner_are_ambiguous(conn):
    assert resolve(conn, "Michael Jackson")["status"] == "ambiguous"
    singer = conn.execute(
        "SELECT c.eligible FROM resolution_candidates c JOIN seed_names s ON s.seed_id = c.seed_id"
        " WHERE s.raw_name = 'Michael Jackson' AND c.qid = 'Q2831'"
    ).fetchone()
    assert singer["eligible"] == 0
    assert scalar(conn, "SELECT COUNT(*) FROM authors WHERE qid = 'Q2831'") == 0
    assert scalar(conn, "SELECT confirmed FROM authors WHERE qid = 'Q167877'") == 0
    for qid in ("Q1381985", "Q1383799"):
        assert scalar(conn, "SELECT confirmed FROM authors WHERE qid = ?", qid) == 0
    assert resolve(conn, "John Gardner")["status"] == "ambiguous"
    assert resolve(conn, "Shelley")["status"] == "ambiguous"


@pytest.mark.parametrize("raw", ["Anónimo", "VV.AA.", "Cide Hamete Benengeli"])
def test_not_an_author(conn, raw):
    assert resolve(conn, raw)["status"] == "not_an_author"


@pytest.mark.parametrize("raw", ["Real Academia Española", "Lonely Planet"])
def test_corporate_authors_have_a_record(conn, raw):
    row = resolve(conn, raw)
    assert row["status"] == "matched"
    kind = scalar(conn, "SELECT entity_type FROM authors WHERE qid = ?", row["qid"])
    assert kind == "organization"


@pytest.mark.parametrize("raw", ["Tomás Ibarrola Sáenz", "Lucía Benavente Ortuño"])
def test_invented_authors_not_found(conn, raw):
    assert resolve(conn, raw)["status"] == "not_found"


# --- iteration 2 invariants --------------------------------------------------------------------


def test_n_eligible_found_equals_stored_eligible(conn):
    assert (
        scalar(
            conn,
            "SELECT COUNT(*) FROM resolutions r WHERE n_eligible_found <> (SELECT COUNT(*) FROM"
            " resolution_candidates c WHERE c.seed_id = r.seed_id AND c.part_no = r.part_no"
            " AND c.eligible = 1)",
        )
        == 0
    )


def test_at_most_three_ineligible_candidates_per_row(conn):
    assert (
        scalar(
            conn,
            "SELECT COALESCE(MAX(n), 0) FROM (SELECT COUNT(*) n FROM resolution_candidates"
            " WHERE eligible = 0 GROUP BY seed_id, part_no)",
        )
        <= 3
    )


def test_reasons_are_always_present(conn):
    assert scalar(conn, "SELECT COUNT(*) FROM resolutions WHERE reason IS NULL") == 0


def test_no_fuzzy_match_through_the_notability_margin(conn):
    assert (
        scalar(
            conn,
            "SELECT COUNT(*) FROM resolutions WHERE decided_by = 'rules' AND status = 'matched'"
            " AND match_type = 'fuzzy' AND reason = 'notability_margin'",
        )
        == 0
    )


def test_notability_margin_is_always_medium(conn):
    assert (
        scalar(
            conn,
            "SELECT COUNT(*) FROM resolutions WHERE reason = 'notability_margin'"
            " AND confidence <> 'medium'",
        )
        == 0
    )


def test_margin_matches_respect_the_per_tier_ratio(conn):
    # Per-tier margins: T1 multi-word 2x, T2 alias 5x, T1 one-word label 10x (the documented
    # exception for Voltaire, Petrarca, Euripides, Sappho, Herodotus). Nothing else is accepted.
    rows = conn.execute(
        "SELECT name, match_type, reason_detail FROM resolutions WHERE status = 'matched'"
        " AND decided_by = 'rules' AND reason = 'notability_margin'"
    ).fetchall()
    assert rows
    for row in rows:
        ratio = float(row["reason_detail"].split("ratio=")[1].split(" ")[0])
        if row["match_type"] == "alias":
            required = 5
        elif " " in row["name"]:
            required = 2
        else:
            required = 10
        assert row["match_type"] in {"label", "alias"}, row["name"]
        assert ratio >= required, (row["name"], ratio)


def test_not_found_has_no_eligible_candidate(conn):
    assert (
        scalar(
            conn,
            "SELECT COUNT(*) FROM resolutions WHERE status = 'not_found' AND n_eligible_found > 0",
        )
        == 0
    )


def test_one_word_and_partial_names_stay_ambiguous(conn):
    for raw in ("Juan Manuel", "Dante", "Brontë", "Guillén", "Goytisolo", "Machado"):
        assert resolve(conn, raw)["status"] == "ambiguous", raw
    juan = scalar(
        conn,
        "SELECT COUNT(*) FROM resolution_candidates c JOIN seed_names s ON s.seed_id = c.seed_id"
        " WHERE s.raw_name = 'Juan Manuel' AND c.qid = 'Q57311' AND c.is_selected = 0",
    )
    assert juan == 1


def test_machado_candidates_include_antonio_and_manuel(conn):
    qids = {
        r[0]
        for r in conn.execute(
            "SELECT c.qid FROM resolution_candidates c JOIN seed_names s ON s.seed_id = c.seed_id"
            " WHERE s.raw_name = 'Machado' AND c.eligible = 1"
        )
    }
    assert {"Q243771", "Q577495"} <= qids  # Antonio and Manuel Machado


def test_homonym_cases_are_in_the_review_queue():
    with open(config.OUTPUT_DIR / "review_queue.csv", encoding="utf-8", newline="") as handle:
        names = {row["raw_name"] for row in csv.DictReader(handle)}
    assert {"Michael Jackson", "John Williams", "Santa Teresa", "Dante"} <= names


def test_translated_given_names_resolve_with_medium_confidence(conn):
    for raw, qid in (("Carlos Dickens", "Q5686"), ("Guillermo Shakespeare", "Q692")):
        row = conn.execute(
            "SELECT r.reason, r.confidence, a.qid FROM seed_names s JOIN resolutions r ON"
            " r.seed_id = s.seed_id LEFT JOIN authors a ON a.author_id = r.author_id"
            " WHERE s.raw_name = ?",
            (raw,),
        ).fetchone()
        assert (row["qid"], row["reason"], row["confidence"]) == (
            qid,
            "given_name_variant",
            "medium",
        )


@pytest.mark.parametrize(
    "raw",
    [
        "Juan Manuel",
        "Santa Teresa",
        "Dante",
        "Brontë",
        "Machado",
        "Guillén",
        "Goytisolo",
        "John Williams",
        "Mary Wollstonecraft Godwin",
    ],
)
def test_homonym_cases_stay_ambiguous_without_override(conn, raw):
    row = conn.execute(
        "SELECT status FROM resolutions r JOIN seed_names s ON s.seed_id = r.seed_id"
        " WHERE s.raw_name = ?",
        (raw,),
    ).fetchone()
    if row is not None:
        assert row["status"] == "ambiguous"
