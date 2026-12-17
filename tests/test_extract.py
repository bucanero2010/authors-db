import pytest

from authors_db import chain, seed
from authors_db.extract import extract_author, parse_time, pick_date
from authors_db.store import Store, build_records

GREG = "http://www.wikidata.org/entity/Q1985727"
JUL = "http://www.wikidata.org/entity/Q1985786"


def time_claim(time, precision=11, rank="normal", calendar=GREG):
    return {
        "rank": rank,
        "mainsnak": {
            "snaktype": "value",
            "datavalue": {
                "value": {"time": time, "precision": precision, "calendarmodel": calendar}
            },
        },
    }


def entity_with(**claims):
    return {"id": "Q1", "claims": claims}


def test_precision_never_invents_month_or_day():
    year_only = parse_time({"time": "+1927-00-00T00:00:00Z", "precision": 9})
    assert (year_only.iso, year_only.year) == ("+1927", 1927)
    month = parse_time({"time": "+1927-03-00T00:00:00Z", "precision": 10})
    assert month.iso == "+1927-03"
    # A stored day is dropped when the declared precision is a year.
    coarse = parse_time({"time": "+1927-03-06T00:00:00Z", "precision": 9})
    assert coarse.iso == "+1927"


def test_century_precision_has_no_year():
    century = parse_time({"time": "+1900-00-00T00:00:00Z", "precision": 7})
    assert century.year is None


def test_bce_year_is_negative():
    value = parse_time({"time": "-0384-00-00T00:00:00Z", "precision": 9, "calendarmodel": JUL})
    assert value.year == -384
    assert value.iso == "-0384"
    assert value.calendar == "julian"


def test_deprecated_values_are_dropped():
    entity = entity_with(
        P569=[
            time_claim("+1900-01-01T00:00:00Z", rank="deprecated"),
            time_claim("+1901-02-03T00:00:00Z"),
        ]
    )
    result = pick_date(entity, "P569")
    assert result.chosen.iso == "+1901-02-03"
    assert not result.conflict
    assert len(result.values) == 1


def test_preferred_beats_normal_without_conflict():
    entity = entity_with(
        P569=[
            time_claim("+1901-02-03T00:00:00Z", rank="normal"),
            time_claim("+1900-00-00T00:00:00Z", precision=9, rank="preferred"),
        ]
    )
    result = pick_date(entity, "P569")
    assert result.chosen.iso == "+1900"
    assert not result.conflict
    assert len(result.values) == 2  # both are kept as facts


def test_highest_precision_wins_and_conflict_is_flagged():
    entity = entity_with(
        P569=[
            time_claim("+1900-00-00T00:00:00Z", precision=9),
            time_claim("+1902-05-06T00:00:00Z", precision=11),
        ]
    )
    result = pick_date(entity, "P569")
    assert result.chosen.iso == "+1902-05-06"
    assert result.conflict


def test_compatible_precisions_are_not_a_conflict():
    entity = entity_with(
        P569=[
            time_claim("+1902-00-00T00:00:00Z", precision=9),
            time_claim("+1902-05-06T00:00:00Z", precision=11),
        ]
    )
    assert not pick_date(entity, "P569").conflict


def test_extract_author_fields():
    entity = {
        "id": "Q42",
        "lastrevid": 123,
        "_retrieved_at": "2026-12-17T10:00:00Z",
        "labels": {"es": {"value": "Autor"}, "en": {"value": "Author"}},
        "descriptions": {"en": {"value": "writer"}},
        "sitelinks": {
            "eswiki": {"title": "Autor Uno"},
            "enwiki": {"title": "Author One"},
            "frwiki": {},
        },
        "claims": {
            "P31": [{"rank": "normal", "mainsnak": {"snaktype": "value",
                     "datavalue": {"value": {"id": "Q5"}}}}],
            "P21": [{"rank": "normal", "mainsnak": {"snaktype": "value",
                     "datavalue": {"value": {"id": "Q6581072"}}}}],
            "P27": [{"rank": "normal", "mainsnak": {"snaktype": "value",
                     "datavalue": {"value": {"id": "Q29"}}}}],
            "P742": [{"rank": "normal", "mainsnak": {"snaktype": "value",
                      "datavalue": {"value": "Nom de plume"}}}],
            "P214": [{"rank": "normal", "mainsnak": {"snaktype": "value",
                      "datavalue": {"value": "1234"}}}],
            "P569": [time_claim("+1927-03-06T00:00:00Z")],
        },
    }  # fmt: skip
    record = extract_author(entity, {"Q29": "España"}.get)
    f = record.fields
    assert f["author_id"] == "wd:Q42"
    assert (f["gender"], f["entity_type"], f["sitelinks"]) == ("female", "human", 3)
    assert f["wikipedia_es"] == "https://es.wikipedia.org/wiki/Autor_Uno"
    assert f["birth_year"] == 1927 and f["death_date"] is None
    assert f["description"] == "writer" and f["viaf"] == "1234"
    assert f["source_revision"] == 123 and f["retrieved_at"] == "2026-12-17T10:00:00Z"
    assert record.citizenships == [("Q29", "España")]
    assert record.pseudonyms == ["Nom de plume"]
    assert record.facts[0]["property"] == "P569"


# --- store, with recorded Wikidata responses -------------------------------------------------

NAMES = ["Tom Wolfe", "Thomas Wolfe", "Michael Jackson", "John Gardner", "Tomás Ibarrola Sáenz",
         "Anónimo", ""]  # fmt: skip


@pytest.fixture
def populated(wikidata, tmp_path):
    rows = [seed.parse_name(i, n) for i, n in enumerate(NAMES, start=1)]
    resolutions = [r for row in rows for r in chain.resolve_row(row, [wikidata])]
    records = build_records(resolutions, lambda q: None)
    store = Store(tmp_path / "t.db")
    store.save(rows, resolutions, records)
    yield store
    store.close()


def q(store, sql, *args):
    return [tuple(r) for r in store.conn.execute(sql, args)]


def test_matched_authors_are_confirmed(populated):
    rows = q(populated, "SELECT qid, confirmed FROM authors WHERE qid IN ('Q216195','Q314256')")
    assert sorted(rows) == [("Q216195", 1), ("Q314256", 1)]


def test_ambiguous_best_candidates_enriched_unconfirmed(populated):
    rows = dict(q(populated, "SELECT qid, confirmed FROM authors"))
    assert rows["Q167877"] == 0
    assert rows["Q1381985"] == 0 and rows["Q1383799"] == 0


def test_non_eligible_candidates_never_enter_authors(populated):
    assert q(populated, "SELECT COUNT(*) FROM authors WHERE qid = 'Q2831'") == [(0,)]
    assert q(
        populated,
        "SELECT eligible FROM resolution_candidates WHERE qid = 'Q2831'",
    ) == [(0,)]
    assert q(
        populated,
        "SELECT COUNT(*) FROM resolution_candidates c JOIN authors a ON a.qid = c.qid"
        " WHERE c.eligible = 0",
    ) == [(0,)]


def test_confirmed_iff_matched(populated):
    assert q(
        populated,
        "SELECT COUNT(*) FROM authors a WHERE a.confirmed ="
        " (NOT EXISTS (SELECT 1 FROM resolutions r WHERE r.author_id = a.author_id"
        " AND r.status = 'matched'))",
    ) == [(0,)]


def test_matched_has_one_selected_ambiguous_none(populated):
    assert (
        q(
            populated,
            "SELECT r.status, SUM(c.is_selected) FROM resolutions r JOIN resolution_candidates c"
            " ON c.seed_id = r.seed_id AND c.part_no = r.part_no GROUP BY r.seed_id, r.part_no"
            " HAVING (r.status = 'matched' AND SUM(c.is_selected) <> 1)"
            " OR (r.status = 'ambiguous' AND SUM(c.is_selected) <> 0)",
        )
        == []
    )


def test_ambiguous_has_two_candidates_and_an_eligible_one(populated):
    assert (
        q(
            populated,
            "SELECT r.seed_id FROM resolutions r JOIN resolution_candidates c ON"
            " c.seed_id = r.seed_id AND c.part_no = r.part_no WHERE r.status = 'ambiguous'"
            " GROUP BY r.seed_id HAVING SUM(c.eligible) < 1 OR COUNT(*) < 2",
        )
        == []
    )


def test_every_seed_has_a_resolution_and_statuses(populated):
    assert q(populated, "SELECT COUNT(*) FROM seed_names") == [(7,)]
    assert q(
        populated,
        "SELECT COUNT(*) FROM seed_names s WHERE NOT EXISTS"
        " (SELECT 1 FROM resolutions r WHERE r.seed_id = s.seed_id)",
    ) == [(0,)]
    statuses = {r[0] for r in q(populated, "SELECT status FROM resolutions")}
    assert statuses == {"matched", "ambiguous", "not_found", "not_an_author"}


def test_save_is_idempotent(wikidata, tmp_path):
    rows = [seed.parse_name(i, n) for i, n in enumerate(NAMES, start=1)]
    resolutions = [r for row in rows for r in chain.resolve_row(row, [wikidata])]
    records = build_records(resolutions, lambda q: None)
    store = Store(tmp_path / "t.db")
    dump = []
    for _ in range(2):
        store.save(rows, resolutions, records)
        dump.append("\n".join(store.conn.iterdump()))
    store.close()
    assert dump[0] == dump[1]


def test_views_exist_and_work(populated):
    assert q(populated, "SELECT COUNT(*) FROM v_seed_enriched")[0][0] == 2
    assert q(populated, "SELECT COUNT(DISTINCT seed_id) FROM v_review_queue")[0][0] == 2


def test_n_eligible_found_matches_stored_eligible_candidates(populated):
    assert q(
        populated,
        "SELECT COUNT(*) FROM resolutions r WHERE n_eligible_found <> (SELECT COUNT(*) FROM"
        " resolution_candidates c WHERE c.seed_id = r.seed_id AND c.part_no = r.part_no"
        " AND c.eligible = 1)",
    ) == [(0,)]
    assert (
        q(
            populated,
            "SELECT MAX(n) FROM (SELECT COUNT(*) n FROM resolution_candidates WHERE eligible = 0"
            " GROUP BY seed_id, part_no)",
        )[0][0]
        <= 3
    )
