import pytest

from authors_db import chain, seed
from authors_db import overrides as ov
from authors_db.candidates.base import T1_LABEL, T3_FUZZY, Candidate
from authors_db.decide import AMBIGUOUS, MATCHED, NOT_AN_AUTHOR, NOT_FOUND, decide


def cand(
    qid, tier=T1_LABEL, sitelinks=10, eligible=True, birth=None, death=None, source="wikidata"
):
    return Candidate(
        source=source,
        external_id=qid,
        label=qid,
        description=None,
        sitelinks=sitelinks,
        search_rank=1,
        match_type=tier,
        score=100.0,
        eligible=eligible,
        reject_reason=None if eligible else "occupation",
        birth_year=birth,
        death_year=death,
    )


def run(wikidata, name, hint=None):
    return decide(wikidata.candidates(name), hint, len(name.split()) == 1)


# --- pure rules ---------------------------------------------------------------------------


def test_single_eligible_is_matched_high():
    d = decide([cand("Q1")])
    assert (d.status, d.selected.external_id, d.confidence) == (MATCHED, "Q1", "high")


def test_no_eligible_is_not_found():
    d = decide([cand("Q1", eligible=False), cand("Q2", tier=None)])
    assert d.status == NOT_FOUND
    assert d.n_candidates == 2


def test_best_tier_wins_over_better_notoriety():
    d = decide([cand("Q1", tier=T3_FUZZY, sitelinks=500), cand("Q2", sitelinks=3)])
    assert d.selected.external_id == "Q2"


def test_margin_rule_two_to_one():
    assert decide([cand("Q1", sitelinks=20), cand("Q2", sitelinks=10)]).status == MATCHED
    assert decide([cand("Q1", sitelinks=19), cand("Q2", sitelinks=10)]).status == AMBIGUOUS


def test_equal_zero_sitelinks_is_ambiguous():
    assert decide([cand("Q1", sitelinks=0), cand("Q2", sitelinks=0)]).status == AMBIGUOUS


def test_non_eligible_notable_namesake_makes_ambiguous():
    base = [cand("Q1", sitelinks=10), cand("Q3", tier=T3_FUZZY, sitelinks=2)]
    d = decide([*base, cand("Q2", sitelinks=30, eligible=False)])
    assert d.status == AMBIGUOUS
    d = decide([*base, cand("Q2", sitelinks=29, eligible=False)])
    assert d.status == MATCHED


def test_single_eligible_with_notable_namesake_is_ambiguous():
    d = decide([cand("Q1", sitelinks=10), cand("Q2", sitelinks=300, eligible=False)])
    assert (d.status, d.reason) == (AMBIGUOUS, "notable_ineligible_homonym")
    assert d.selected is None
    assert len(d.candidates) == 2
    assert sum(c.eligible for c in d.candidates) == 1


def test_seed_years_must_agree():
    ok = decide([cand("Q1", birth=1802, death=1870)], (1802, 1870))
    bad = decide([cand("Q1", birth=1824, death=1895), cand("Q2", sitelinks=1)], (1802, 1870))
    assert ok.status == MATCHED
    assert bad.status == AMBIGUOUS


def test_seed_years_pick_the_consistent_candidate():
    d = decide(
        [cand("Q1", sitelinks=100, birth=1824), cand("Q2", sitelinks=90, birth=1802, death=1870)],
        (1802, 1870),
    )
    assert d.selected.external_id == "Q2"


def test_t2_unique_high_and_t2_shared_medium():
    assert decide([cand("Q1", tier="alias")]).confidence == "high"
    shared = decide([cand("Q1", tier="alias", sitelinks=50), cand("Q2", tier="alias")])
    assert shared.confidence == "medium"
    assert decide([cand("Q1", tier=T3_FUZZY)]).confidence == "medium"


def test_secondary_source_is_low():
    assert decide([cand("OL1A", source="openlibrary")]).confidence == "low"


def test_determinism():
    cands = [cand("Q5", sitelinks=7), cand("Q3", sitelinks=7), cand("Q9", sitelinks=7)]
    assert decide(cands).candidates == decide(list(reversed(cands))).candidates


def test_all_eligible_are_stored_and_ineligible_are_capped():
    cands = [cand(f"Q{i}", eligible=False, sitelinks=100 - i) for i in range(1, 8)]
    cands += [cand(f"Q{50 + i}", sitelinks=i, tier="alias") for i in range(10)]
    d = decide(cands)
    stored = d.candidates
    assert sum(c.eligible for c in stored) == 10  # none dropped, however many there are
    assert sum(not c.eligible for c in stored) == 3
    assert all(c.eligible for c in stored[:10])  # eligible first
    assert d.n_eligible_found == 10


def test_ineligible_exact_labels_are_kept_first():
    cands = [
        cand("Q1", tier=T3_FUZZY, eligible=False, sitelinks=500),
        cand("Q2", eligible=False, sitelinks=1),
        cand("Q3"),
    ]
    stored = decide(cands).candidates
    assert [c.external_id for c in stored] == ["Q3", "Q2", "Q1"]


def test_candidates_without_name_match_are_not_stored():
    d = decide([cand("Q1"), cand("Q2", tier=None)])
    assert [c.external_id for c in d.candidates] == ["Q1"]


def test_margin_uses_every_eligible_candidate_not_a_truncated_set():
    # The runner-up sits behind many ineligible candidates but must still block the margin.
    cands = [cand(f"Q{i}", eligible=False, sitelinks=3) for i in range(1, 7)]
    cands += [cand("Q10", sitelinks=30), cand("Q11", sitelinks=20)]
    assert decide(cands).status == AMBIGUOUS


# --- A2/A3/A4: fuzzy and single-token rules, reasons -------------------------------------------


def test_reason_codes_for_plain_cases():
    assert decide([cand("Q1")]).reason == "unique_label"
    assert decide([cand("Q1", tier="alias")]).reason == "unique_alias"
    assert decide([cand("Q1", tier=T3_FUZZY)]).reason == "unique_fuzzy"
    assert decide([]).reason == "no_candidates"
    assert (
        decide([cand("Q1", sitelinks=20), cand("Q2", sitelinks=10)]).reason == "notability_margin"
    )
    assert decide([cand("Q1", sitelinks=5), cand("Q2", sitelinks=5)]).reason == "multiple_eligible"


def test_notability_margin_is_always_medium():
    d = decide([cand("Q1", sitelinks=100), cand("Q2", sitelinks=10)])
    assert (d.status, d.reason, d.confidence) == (MATCHED, "notability_margin", "medium")


def test_fuzzy_never_uses_the_margin():
    d = decide([cand("Q1", tier=T3_FUZZY, sitelinks=500), cand("Q2", tier=T3_FUZZY, sitelinks=1)])
    assert d.status == AMBIGUOUS


def test_fuzzy_subset_candidates_go_to_review():
    a = cand("Q1", tier=T3_FUZZY, sitelinks=90)
    b = cand("Q2", tier=T3_FUZZY, sitelinks=3)
    a.fuzzy_subset = True
    d = decide([a, b])
    assert (d.status, d.reason) == (AMBIGUOUS, "fuzzy_subset")


def test_single_word_fuzzy_is_always_ambiguous():
    d = decide([cand("Q1", tier=T3_FUZZY)], single_token=True)
    assert (d.status, d.reason) == (AMBIGUOUS, "single_token_nonunique")


def test_single_word_unique_label_and_alias():
    assert decide([cand("Q1")], single_token=True).confidence == "high"
    alias = decide([cand("Q1", tier="alias")], single_token=True)
    assert (alias.status, alias.confidence, alias.reason) == (MATCHED, "medium", "unique_alias")


def test_multi_word_exact_label_beats_fuzzy_rivals():
    rival = cand("Q2", tier=T3_FUZZY, sitelinks=400)
    d = decide([cand("Q1", sitelinks=3), rival])
    assert (d.status, d.selected.external_id, d.reason) == (MATCHED, "Q1", "unique_label")


def test_margin_ratio_by_match_type_and_word_count():
    def run_case(tier, ratio, single, rival_tier=T3_FUZZY):
        winner = cand("Q1", tier=tier, sitelinks=10 * ratio)
        rival = cand("Q2", tier=rival_tier, sitelinks=10)
        return decide([winner, rival], single_token=single)

    # (tier, words) -> required ratio: T1 multi 2x, T2 5x, T1 single 10x, T2 single 5x
    for tier, single, required in (("label", False, 2), ("alias", False, 5),
                                   ("label", True, 10), ("alias", True, 5)):  # fmt: skip
        ok = run_case(tier, required, single, "label" if tier == "label" else T3_FUZZY)
        assert ok.status == MATCHED and ok.reason == "notability_margin", (tier, single)
        assert ok.confidence == "medium"
        assert f"ratio={required:.1f}" in ok.detail
        low = run_case(tier, required - 0.5, single, "label" if tier == "label" else T3_FUZZY)
        assert low.status == AMBIGUOUS, (tier, single)


def test_no_fuzzy_candidate_is_ever_accepted_by_margin():
    d = decide([cand("Q1", tier=T3_FUZZY, sitelinks=1000), cand("Q2", tier=T3_FUZZY, sitelinks=1)])
    assert d.status == AMBIGUOUS
    d = decide([cand("Q1", tier=T3_FUZZY, sitelinks=1000)], single_token=True)
    assert d.status == AMBIGUOUS


def test_alias_must_beat_a_strong_fuzzy_rival():
    d = decide([cand("Q1", tier="alias", sitelinks=110), cand("Q2", tier=T3_FUZZY, sitelinks=88)])
    assert d.status == AMBIGUOUS


def test_fuzzy_rivals_count_only_without_an_exact_match():
    d = decide([cand("Q1", tier=T3_FUZZY), cand("Q2", tier=T3_FUZZY)], single_token=True)
    assert d.status == AMBIGUOUS


def test_single_word_nonunique_needs_a_huge_margin():
    assert (
        decide([cand("Q1", sitelinks=30), cand("Q2", sitelinks=10)], single_token=True).status
        == AMBIGUOUS
    )
    big = decide([cand("Q1", sitelinks=100), cand("Q2", sitelinks=10)], single_token=True)
    assert (big.status, big.reason, big.confidence) == (MATCHED, "notability_margin", "medium")


# --- recorded cases (no network) ---------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "qid"),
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
        ("Alexandre Dumas", "Q38337"),
        ("Alexandre Dumas fils", "Q169150"),
        ("Camilo José Cela", "Q132589"),
        ("Álvaro de Campos", "Q8076778"),
    ],
)
def test_matched_cases(wikidata, name, qid):
    d = run(wikidata, name)
    assert d.status == MATCHED
    assert d.selected.external_id == qid


def test_michael_jackson_is_ambiguous_with_rejected_namesake(wikidata):
    d = run(wikidata, "Michael Jackson")
    assert d.status == AMBIGUOUS
    by_id = {c.external_id: c for c in d.candidates}
    assert by_id["Q2831"].eligible is False
    assert by_id["Q167877"].eligible is True
    assert sum(c.eligible for c in d.candidates) >= 2


def test_john_gardner_is_ambiguous(wikidata):
    d = run(wikidata, "John Gardner")
    assert d.status == AMBIGUOUS
    assert {"Q1381985", "Q1383799"} <= {c.external_id for c in d.candidates if c.eligible}


def test_invented_authors_are_not_found(wikidata):
    assert run(wikidata, "Tomás Ibarrola Sáenz").status == NOT_FOUND
    assert run(wikidata, "Lucía Benavente Ortuño").status == NOT_FOUND


def test_mary_wollstonecraft_godwin_is_ambiguous_until_reviewed(wikidata):
    # Two eligible exact aliases (Mary Shelley, Mary Wollstonecraft): documented deviation.
    d = run(wikidata, "Mary Wollstonecraft Godwin")
    assert d.status == AMBIGUOUS
    assert {"Q47152", "Q101638"} <= {c.external_id for c in d.candidates}


# --- chain and seed classes ---------------------------------------------------------------


def test_placeholders_and_organizations_are_not_authors(wikidata):
    for raw in ("Anónimo", "VV.AA.", "Real Academia Española", ""):
        row = seed.parse_name(1, raw)
        out = chain.resolve_row(row, [wikidata])
        assert [r.decision.status for r in out] == [NOT_AN_AUTHOR]


def test_multi_author_row_is_split(wikidata):
    class Stub:
        source = "wikidata"

        def candidates(self, name):
            return [cand(f"Q{len(name)}")]

    row = seed.parse_name(7, "Jorge Luis Borges y Adolfo Bioy Casares")
    out = chain.resolve_row(row, [Stub()])
    assert [(r.seed_id, r.part_no, r.name) for r in out] == [
        (7, 1, "Jorge Luis Borges"),
        (7, 2, "Adolfo Bioy Casares"),
    ]


def test_ambiguous_does_not_fall_through_to_next_source():
    class Ambiguous:
        source = "wikidata"

        def candidates(self, name):
            return [cand("Q1", sitelinks=5), cand("Q2", sitelinks=5)]

    class Second:
        source = "openlibrary"
        called = False

        def candidates(self, name):
            Second.called = True
            return [cand("OL1A", source="openlibrary")]

    decision, _ = chain.resolve_name("X Y", None, [Ambiguous(), Second()])
    assert decision.status == AMBIGUOUS
    assert not Second.called


def test_not_found_falls_through_with_low_confidence():
    class Empty:
        source = "wikidata"

        def candidates(self, name):
            return []

    class Second:
        source = "openlibrary"

        def candidates(self, name):
            return [cand("OL1A", source="openlibrary")]

    decision, _ = chain.resolve_name("X Y", None, [Empty(), Second()])
    assert decision.status == MATCHED
    assert decision.source == "openlibrary"
    assert decision.confidence == "low"


# --- overrides -----------------------------------------------------------------------------


def override(action, qid="", reason="reviewed"):
    return ov.Override("mary wollstonecraft godwin", action, qid, reason, "2026-12-17")


def resolve_godwin(wikidata, overrides):
    row = seed.parse_name(1, "Mary Wollstonecraft Godwin")
    report = chain.OverrideReport()
    out = chain.resolve_row(row, [wikidata], overrides, report)
    return out[0], report


def test_override_applies_and_is_retired(wikidata):
    base, _ = resolve_godwin(wikidata, {})
    assert base.decision.status == AMBIGUOUS

    sel = {"mary wollstonecraft godwin": [override(ov.SELECT, "Q47152")]}
    applied, report = resolve_godwin(wikidata, sel)
    assert applied.decision.status == MATCHED
    assert applied.decision.selected.external_id == "Q47152"
    assert applied.decision.decided_by == "override"
    assert applied.decision.source == "override"
    assert report.applied[ov.SELECT] == 1

    retired, _ = resolve_godwin(wikidata, {})
    assert retired.decision.status == base.decision.status == AMBIGUOUS
    assert retired.decision.decided_by == "rules"


def test_reject_override_resolves_ambiguity(wikidata):
    rej = {"mary wollstonecraft godwin": [override(ov.REJECT, "Q101638")]}
    out, report = resolve_godwin(wikidata, rej)
    assert out.decision.status == MATCHED
    assert out.decision.selected.external_id == "Q47152"
    assert report.applied[ov.REJECT] == 1


def test_not_an_author_override(wikidata):
    out, _ = resolve_godwin(wikidata, {"mary wollstonecraft godwin": [override(ov.NOT_AN_AUTHOR)]})
    assert out.decision.status == NOT_AN_AUTHOR
    assert out.decision.decided_by == "override"


def test_stale_override_is_reported_and_ignored(wikidata):
    class NoFetch:
        source = "wikidata"

        def candidates(self, name):
            return wikidata.candidates(name)

        def candidate_by_id(self, qid, name):
            return None

    row = seed.parse_name(1, "Mary Wollstonecraft Godwin")
    report = chain.OverrideReport()
    out = chain.resolve_row(
        row, [NoFetch()], {"mary wollstonecraft godwin": [override(ov.SELECT, "Q999")]}, report
    )
    assert out[0].decision.status == AMBIGUOUS
    assert len(report.stale) == 1


def test_load_overrides(tmp_path):
    path = tmp_path / "overrides.csv"
    path.write_text(
        "name_key,action,qid,reason,reviewed_at\nshelley,select,Q47152,famous one,2026-12-17\n",
        encoding="utf-8",
    )
    loaded = ov.load_overrides(path)
    assert loaded["shelley"][0].qid == "Q47152"
    assert ov.load_overrides(tmp_path / "missing.csv") == {}
    path.write_text("name_key,action,qid,reason,reviewed_at\nx,bogus,,r,d\n", encoding="utf-8")
    with pytest.raises(ValueError):
        ov.load_overrides(path)


def run1(wikidata, name):
    return decide(wikidata.candidates(name), None, len(name.split()) == 1)


@pytest.mark.parametrize(
    "name", ["Juan Manuel", "Rosalía", "Dante", "Brontë", "Machado", "Shelley"]
)
def test_ambiguous_one_word_and_partial_names(wikidata, name):
    d = run1(wikidata, name)
    assert d.status == AMBIGUOUS
    assert d.selected is None
    assert any(c.eligible for c in d.candidates)


def test_juan_manuel_keeps_juan_manuel_santos_unselected(wikidata):
    d = run1(wikidata, "Juan Manuel")
    assert "Q57311" in {c.external_id for c in d.candidates}
    assert d.selected is None


def test_machado_keeps_antonio_and_manuel_machado(wikidata):
    d = run1(wikidata, "Machado")
    ids = {c.external_id for c in d.candidates if c.eligible}
    assert "Q243771" in ids  # Antonio Machado
    assert any(c.label and "Manuel Machado" in c.label for c in d.candidates)


def test_bronte_with_ineligible_candidates_ahead_keeps_all_eligible(wikidata):
    found = wikidata.candidates("Brontë")
    d = decide(found, None, True)
    eligible_found = [c for c in found if c.eligible and c.tier is not None]
    assert d.status == AMBIGUOUS
    assert len([c for c in d.candidates if c.eligible]) == len(eligible_found) >= 3
    assert len([c for c in d.candidates if not c.eligible]) <= 3


@pytest.mark.parametrize(
    ("name", "qid"), [("Voltaire", "Q9068"), ("Stendhal", "Q502"), ("Molière", "Q687")]
)
def test_french_one_word_pen_names_stay_matched(wikidata, name, qid):
    d = run1(wikidata, name)
    assert (d.status, d.selected.external_id) == (MATCHED, qid)
    assert d.reason in ("unique_label", "notability_margin")
    assert d.confidence in ("high", "medium")


@pytest.mark.parametrize("name", ["Voltaire", "Petrarca", "Eurípides", "Safo", "Heródoto"])
def test_one_word_pen_names_stay_matched(wikidata, name):
    d = run1(wikidata, name)
    assert d.status == MATCHED
    assert d.reason in ("unique_label", "notability_margin")
    if d.reason == "notability_margin":
        assert d.confidence == "medium"
        assert float(d.detail.split("ratio=")[1].split()[0]) >= 10


def test_voltaire_needs_and_passes_the_ten_fold_margin(wikidata):
    d = run1(wikidata, "Voltaire")
    assert (d.reason, d.confidence) == ("notability_margin", "medium")
    assert float(d.detail.split("ratio=")[1].split()[0]) >= 10


@pytest.mark.parametrize("name", ["Plato", "Virgil", "Horace"])
def test_fuzzy_rivals_do_not_block_a_unique_exact_label(name):
    d = decide(
        [cand("Q1", sitelinks=100), cand("Q2", tier=T3_FUZZY, sitelinks=99)], single_token=True
    )
    assert (d.status, d.reason) == (MATCHED, "unique_label")


def test_santa_teresa_is_ambiguous_with_teresa_de_lisieux_listed(wikidata):
    d = run(wikidata, "Santa Teresa")
    assert d.status == AMBIGUOUS
    assert {"Q174880", "Q181715"} <= {c.external_id for c in d.candidates if c.eligible}


@pytest.mark.parametrize("name", ["Guillén", "Goytisolo", "Machado", "Brontë"])
def test_close_one_word_namesakes_stay_ambiguous(wikidata, name):
    assert run1(wikidata, name).status == AMBIGUOUS


@pytest.mark.parametrize(
    ("name", "qid"), [("Gabo", "Q5878"), ("Clarín", "Q312747"), ("Dostoyevsky", "Q991")]
)
def test_exact_alias_beats_fuzzy_namesakes(wikidata, name, qid):
    d = run(wikidata, name)
    assert (d.status, d.selected.external_id, d.decided_by) == (MATCHED, qid, "rules")


def test_juan_manuel_has_only_fuzzy_candidates_and_stays_ambiguous(wikidata):
    d = run(wikidata, "Juan Manuel")
    assert d.status == AMBIGUOUS
    assert all(c.match_type == "fuzzy" for c in d.candidates if c.eligible)


# --- A6: given-name exonym fallback ---------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "qid"), [("Carlos Dickens", "Q5686"), ("Guillermo Shakespeare", "Q692")]
)
def test_given_name_variant_resolves_translated_names(wikidata, raw, qid):
    out = chain.resolve_row(seed.parse_name(1, raw), [wikidata])
    d = out[0].decision
    assert (d.status, d.selected.external_id) == (MATCHED, qid)
    assert d.reason == "given_name_variant"
    assert d.confidence == "medium"
    assert d.match_type == "alias"  # never better than T2
    assert out[0].name == raw  # the name as given is preserved


def test_variant_is_not_used_when_the_name_already_matches(wikidata, fixture_http):
    fixture_http.requested.clear()
    out = chain.resolve_row(seed.parse_name(1, "Carlos Fuentes"), [wikidata])
    assert out[0].decision.reason != "given_name_variant"
    assert out[0].decision.selected.external_id == "Q154691"
    assert not any("Charles Fuentes" in k for k in fixture_http.requested)


def test_given_name_variants_dictionary():
    assert chain.given_name_variants("Carlos Dickens") == ["Charles Dickens"]
    assert chain.given_name_variants("Juan Jacobo Rousseau") == ["Jean-Jacques Rousseau"]
    assert chain.given_name_variants("León Tolstói") == ["Leo Tolstói", "Lev Tolstói"]
    assert chain.given_name_variants("Carlos") == []
    assert chain.given_name_variants("Dante Alighieri") == []


def test_variant_that_does_not_match_leaves_not_found():
    class Empty:
        source = "wikidata"

        def candidates(self, name):
            return []

    decision, _ = chain.resolve_name("Carlos Nadie", None, [Empty()])
    assert decision.status == NOT_FOUND


@pytest.mark.parametrize(("name", "qid"), [("Thomas Mann", "Q37030"), ("Ma Jian", "Q389454")])
def test_stray_search_hint_in_unsearched_language_is_ignored(wikidata, name, qid):
    # wbsearchentities returns Thomas Hardy (Q132805) with match.language="hif" and text
    # "Thomas Mann"; trusting that hint made the rival a T1 and Mann ambiguous.
    d = run(wikidata, name)
    assert d.status == MATCHED
    assert d.selected.external_id == qid
