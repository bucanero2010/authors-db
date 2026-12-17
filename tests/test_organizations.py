"""Corporate authors: an organization seed row gets a record when Wikidata has one."""

from authors_db import chain, config, seed
from authors_db.candidates.wikidata import WikidataGenerator
from authors_db.decide import MATCHED, NOT_AN_AUTHOR
from authors_db.extract import extract_author


def snak(qid):
    value = {"value": {"id": qid}}
    return {"rank": "normal", "mainsnak": {"snaktype": "value", "datavalue": value}}


def item(qid, label, p31=(), p279=(), sitelinks=10):
    claims = {}
    if p31:
        claims["P31"] = [snak(q) for q in p31]
    if p279:
        claims["P279"] = [snak(q) for q in p279]
    return {
        "id": qid,
        "labels": {"es": {"language": "es", "value": label}},
        "aliases": {},
        "descriptions": {},
        "sitelinks": {f"site{i}": {} for i in range(sitelinks)},
        "claims": claims,
    }


class FakeHttp:
    """Tiny Wikidata: a search result list and a set of items."""

    def __init__(self, hits, items):
        self.hits, self.items = hits, {i["id"]: i for i in items}

    def get_json(self, url, params=None):
        if params["action"] == "wbsearchentities":
            return {"search": self.hits if params["language"] == "es" else []}
        ids = params["ids"].split("|")
        return {"entities": {q: self.items[q] for q in ids if q in self.items}}


def hit(qid, label):
    return {"id": qid, "label": label, "match": {"type": "label", "language": "es", "text": label}}


ITEMS = [
    item("Q1", "Real Academia Española", p31=["Q10"], sitelinks=45),
    item("Q2", "Real Academia Española", p31=["Q50"], sitelinks=1),  # a song: not an organization
    item("Q10", "academia", p279=["Q11"]),
    item("Q11", "sociedad erudita", p279=["Q43229"]),
    item("Q50", "canción"),
]


def generator():
    return WikidataGenerator(
        FakeHttp([hit("Q1", "Real Academia Española"), hit("Q2", "Real Academia Española")], ITEMS)
    )


def test_organization_types_are_found_through_subclass_chain():
    found = generator().organization_candidates("Real Academia Española")
    cands = {c.external_id: c for c in found}
    assert cands["Q1"].eligible and cands["Q1"].entity["is_organization"]
    assert not cands["Q2"].eligible


def test_organization_row_is_matched_to_the_organization():
    row = seed.parse_name(1, "Real Academia Española")
    (res,) = chain.resolve_row(row, [generator()])
    assert res.decision.status == MATCHED
    assert res.decision.selected.external_id == "Q1"


def test_organization_without_a_match_stays_not_an_author():
    gen = WikidataGenerator(FakeHttp([], []))
    row = seed.parse_name(1, "Real Academia Española")
    (res,) = chain.resolve_row(row, [gen])
    assert res.decision.status == NOT_AN_AUTHOR


def test_record_of_an_organization_has_its_entity_type():
    cands = generator().organization_candidates("Real Academia Española")
    record = extract_author(cands[0].entity, lambda q: None)
    assert record.fields["entity_type"] == "organization"
    assert config.ORGANIZATION == "Q43229"


def test_notable_works_prefer_rank_drop_deprecated_and_cap_at_five():
    from authors_db.extract import notable_work_ids

    def claim(qid, rank="normal"):
        return {**snak(qid), "rank": rank}

    claims = [claim("Q1"), claim("Q2", "deprecated"), claim("Q3", "preferred")]
    claims += [claim(f"Q{n}") for n in range(10, 17)] + [claim("Q1")]
    ids = notable_work_ids({"claims": {"P800": claims}})
    assert ids[0] == "Q3" and "Q2" not in ids and ids.count("Q1") == 1
    assert len(ids) == config.MAX_NOTABLE_WORKS == 5
