import pytest

from authors_db import config
from authors_db.candidates import base
from authors_db.candidates.wikidata import (
    eligibility,
    match_tier,
    quoted_nicknames,
    script_language,
    year_of,
)


def by_id(candidates, qid):
    return next(c for c in candidates if c.external_id == qid)


def test_config_qids_match_wikidata_labels():
    # Labels verified against Wikidata on 2026-12-17.
    assert config.HUMAN == "Q5"
    assert config.PSEUDONYM_TYPES["Q19913602"] == "house name"
    assert config.WRITING_OCCUPATIONS["Q6625963"] == "novelist"


@pytest.mark.parametrize(
    ("name", "qid", "tier"),
    [
        ("Ellis Bell", "Q80137", base.T2_ALIAS),
        ("J. D. Robb", "Q231356", base.T2_ALIAS),
        ("Фёдор Достоевский", "Q991", base.T2_ALIAS),
        ("Fiódor Dostoievski", "Q991", base.T1_LABEL),
        ("Dostoyevsky", "Q991", base.T2_ALIAS),
        ("Lucila Godoy Alcayaga", "Q80871", base.T2_ALIAS),
        ("Ellery Queen", "Q586362", base.T1_LABEL),
        ("Tom Wolfe", "Q216195", base.T1_LABEL),
        ("Thomas Wolfe", "Q314256", base.T1_LABEL),
        ("Alexandre Dumas fils", "Q169150", base.T1_LABEL),
        ("Camilo José Cela", "Q132589", base.T1_LABEL),
        ("Álvaro de Campos", "Q8076778", base.T1_LABEL),
        ("Carmen Mola", "Q99653031", base.T1_LABEL),
    ],
)
def test_expected_candidate_is_eligible_with_tier(wikidata, name, qid, tier):
    candidate = by_id(wikidata.candidates(name), qid)
    assert candidate.eligible
    assert candidate.match_type == tier


def test_alexandre_dumas_father_is_t1_and_son_is_not(wikidata):
    found = wikidata.candidates("Alexandre Dumas")
    assert by_id(found, "Q38337").match_type == base.T1_LABEL
    assert by_id(found, "Q169150").match_type != base.T1_LABEL


def test_michael_jackson_singer_rejected_for_occupation(wikidata):
    found = wikidata.candidates("Michael Jackson")
    singer = by_id(found, "Q2831")
    assert not singer.eligible
    assert singer.reject_reason == base.REJECT_OCCUPATION
    assert singer.match_type == base.T1_LABEL
    assert by_id(found, "Q167877").eligible
    assert by_id(found, "Q1928065").reject_reason == base.REJECT_TYPE  # disambiguation page


def test_john_gardner_has_two_eligible_t1(wikidata):
    found = wikidata.candidates("John Gardner")
    eligible = {c.external_id for c in found if c.eligible and c.match_type == base.T1_LABEL}
    assert {"Q1381985", "Q1383799"} <= eligible


def test_invented_names_have_no_candidates(wikidata):
    assert wikidata.candidates("Tomás Ibarrola Sáenz") == []
    assert wikidata.candidates("Lucía Benavente Ortuño") == []


def test_birth_and_death_years(wikidata):
    tom = by_id(wikidata.candidates("Tom Wolfe"), "Q216195")
    assert (tom.birth_year, tom.death_year) == (1930, 2018)


def test_short_alias_contained_in_query_is_not_fuzzy():
    # "Cela" is an alias of Camilo José Cela, but it must not match "Cela Conde" by itself.
    assert match_tier("cela conde", ["Camilo José Cela"], ["Cela"])[0] is None
    assert match_tier("dostoyevsky", ["Fyodor Dostoyevsky"], [])[0] == base.T3_FUZZY


def test_year_of_negative_and_missing():
    entity = {
        "claims": {
            "P569": [
                {
                    "rank": "normal",
                    "mainsnak": {
                        "snaktype": "value",
                        "datavalue": {"value": {"time": "-0384-00-00T00:00:00Z"}},
                    },
                }
            ]
        }
    }
    assert year_of(entity, "P569") == -384
    assert year_of(entity, "P570") is None


def test_eligibility_rules():
    def entity(p31, p106=()):
        def snak(q):
            return {
                "rank": "normal",
                "mainsnak": {"snaktype": "value", "datavalue": {"value": {"id": q}}},
            }

        return {"claims": {"P31": [snak(q) for q in p31], "P106": [snak(q) for q in p106]}}

    assert eligibility(entity(["Q5"], ["Q36180"])) == (True, None)
    assert eligibility(entity(["Q5"], ["Q177220"])) == (False, base.REJECT_OCCUPATION)
    assert eligibility(entity(["Q4167410"])) == (False, base.REJECT_TYPE)
    assert eligibility(entity(["Q19913602"])) == (True, None)  # house name, no P106 needed


def test_script_language():
    assert script_language("Фёдор Достоевский") == "ru"
    assert script_language("Nguyễn Du") is None


def test_single_word_queries_search_with_a_larger_limit(wikidata, fixture_http):
    found = wikidata.candidates("Brontë")
    assert sum(c.eligible for c in found) >= 3
    searches = [k for k in fixture_http.requested if '"wbsearchentities"' in k and "Bront" in k]
    assert searches and all('"limit": 20' in k for k in searches)


def test_quoted_nickname_counts_as_an_alias():
    assert quoted_nicknames("Leopoldo García-Alas Ureña «Clarín»") == ["Clarín"]
    assert match_tier("clarin", ["Leopoldo Alas, Clarín"], ["Leopoldo Alas «Clarín»"])[0] == (
        base.T2_ALIAS
    )
    assert match_tier("clarin", ["Leopoldo Alas"], [])[0] is None


def test_homonym_heavy_query_is_searched_again_with_a_wide_page(wikidata, fixture_http):
    # "Santa Teresa" returns many places; Teresa de Lisieux only shows up in the wide search.
    found = wikidata.candidates("Santa Teresa")
    eligible = {c.external_id for c in found if c.eligible}
    assert {"Q174880", "Q181715"} <= eligible  # Teresa de Jesus and Teresa de Lisieux
    wide = [
        k
        for k in fixture_http.requested
        if '"wbsearchentities"' in k and "Santa Teresa" in k and '"limit": 20' in k
    ]
    assert wide


def test_only_homonym_heavy_queries_use_the_wide_page(wikidata, fixture_http):
    fixture_http.requested.clear()
    wikidata.candidates("Carmen Mola")
    assert not any('"limit": 20' in k for k in fixture_http.requested)
