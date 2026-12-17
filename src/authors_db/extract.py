"""Turn a Wikidata entity into the fields stored in `authors` and its child tables."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from urllib.parse import quote

from authors_db import config
from authors_db.candidates.wikidata import item_ids

_TIME_RE = re.compile(r"^([+-])(\d+)-(\d\d)-(\d\d)T")
RANK_ORDER = {"preferred": 0, "normal": 1}


@dataclass(frozen=True)
class DateValue:
    iso: str  # signed, truncated to the precision, e.g. "+1927-03-06", "+1927", "-0384"
    precision: int
    year: int | None  # only when the precision is a year or better
    calendar: str
    rank: str


@dataclass
class DateResult:
    chosen: DateValue | None = None
    conflict: bool = False
    values: list[DateValue] = field(default_factory=list)


@dataclass
class AuthorRecord:
    fields: dict
    citizenships: list[tuple[str, str | None]] = field(default_factory=list)
    languages: list[tuple[str, str | None]] = field(default_factory=list)
    pseudonyms: list[str] = field(default_factory=list)
    facts: list[dict] = field(default_factory=list)
    works: list[tuple[str, str | None, str | None]] = field(default_factory=list)


def parse_time(value: dict, rank: str = "normal") -> DateValue | None:
    """Parse a Wikidata time value. Never invents a month or a day."""
    match = _TIME_RE.match(value.get("time", ""))
    if not match:
        return None
    sign, year_text, month, day = match.groups()
    precision = int(value.get("precision", 0))
    year = int(year_text)
    iso = f"{sign}{year:04d}"
    if precision >= 10 and month != "00":
        iso += f"-{month}"
        if precision >= 11 and day != "00":
            iso += f"-{day}"
    calendar = config.CALENDARS.get(value.get("calendarmodel", "").rsplit("/", 1)[-1], "unknown")
    return DateValue(
        iso=iso,
        precision=precision,
        year=(-year if sign == "-" else year) if precision >= 9 else None,
        calendar=calendar,
        rank=rank,
    )


def _agree(a: DateValue, b: DateValue) -> bool:
    """Two dates agree when they coincide at the coarser of their two precisions."""
    common = min(a.precision, b.precision)
    if common < 9:
        return True
    length = {9: 5, 10: 8}.get(common, 11)  # "+YYYY", "+YYYY-MM", "+YYYY-MM-DD"
    return a.iso[:length] == b.iso[:length]


def pick_date(entity: dict, prop: str) -> DateResult:
    """Wikidata ranks: drop deprecated, preferred beats normal, then highest precision."""
    values = []
    for claim in entity.get("claims", {}).get(prop, []):
        rank = claim.get("rank", "normal")
        snak = claim.get("mainsnak", {})
        if rank == "deprecated" or snak.get("snaktype") != "value":
            continue
        parsed = parse_time(snak["datavalue"]["value"], rank)
        if parsed:
            values.append(parsed)
    if not values:
        return DateResult()
    if any(v.rank == "preferred" for v in values):
        candidates = [v for v in values if v.rank == "preferred"]
    else:
        candidates = values
    chosen = sorted(candidates, key=lambda v: (-v.precision, v.iso))[0]
    conflict = any(not _agree(chosen, v) for v in candidates)
    return DateResult(chosen, conflict, values)


def _strings(entity: dict, prop: str) -> list[str]:
    out = []
    for claim in entity.get("claims", {}).get(prop, []):
        snak = claim.get("mainsnak", {})
        if claim.get("rank") == "deprecated" or snak.get("snaktype") != "value":
            continue
        value = snak["datavalue"]["value"]
        text = value.get("text") if isinstance(value, dict) else value
        if text and text not in out:
            out.append(text)
    return out


def wikipedia_url(entity: dict, site: str) -> str | None:
    link = entity.get("sitelinks", {}).get(site)
    if not link or not link.get("title"):
        return None
    return config.SITE_URLS[site] + quote(link["title"].replace(" ", "_"), safe="_(),'-")


def collect_label_ids(entity: dict) -> list[str]:
    """QIDs whose labels we need to fetch for this entity."""
    ids = list(item_ids(entity, "P27")) + list(item_ids(entity, "P1412"))
    ids += [q for q in item_ids(entity, "P21") if q not in config.GENDERS]
    return ids


def notable_work_ids(entity: dict) -> list[str]:
    """P800 values, preferred rank first, deprecated dropped, at most MAX_NOTABLE_WORKS."""
    claims = [
        c for c in entity.get("claims", {}).get("P800", []) if c.get("rank") != "deprecated"
    ]
    claims.sort(key=lambda c: c.get("rank") != "preferred")  # stable: keeps Wikidata order
    ids = []
    for claim in claims:
        value = claim.get("mainsnak", {}).get("datavalue", {}).get("value", {})
        if isinstance(value, dict) and value.get("id") and value["id"] not in ids:
            ids.append(value["id"])
    return ids[: config.MAX_NOTABLE_WORKS]


def extract_author(
    entity: dict,
    label_of: Callable[[str], str | None],
    titles_of: Callable[[str], tuple[str | None, str | None] | None] | None = None,
) -> AuthorRecord:
    qid = entity["id"]
    labels = entity.get("labels", {})
    descriptions = entity.get("descriptions", {})
    types = item_ids(entity, "P31")
    entity_type = next((config.ENTITY_TYPES[t] for t in types if t in config.ENTITY_TYPES), None)
    if entity.get("is_organization"):
        entity_type = "organization"

    organization = bool(entity.get("is_organization"))
    gender = None
    for gender_qid in [] if organization else item_ids(entity, "P21"):
        gender = config.GENDERS.get(gender_qid) or label_of(gender_qid)
        break

    birth, death = pick_date(entity, "P569"), pick_date(entity, "P570")
    retrieved_at = entity.get("_retrieved_at")

    def date_fields(prefix: str, result: DateResult) -> dict:
        chosen = result.chosen
        return {
            f"{prefix}_date": chosen.iso if chosen else None,
            f"{prefix}_precision": chosen.precision if chosen else None,
            f"{prefix}_year": chosen.year if chosen else None,
            f"{prefix}_calendar": chosen.calendar if chosen else None,
            f"{prefix}_conflict": int(result.conflict),
        }

    def first(prop: str) -> str | None:
        values = _strings(entity, prop)
        return values[0] if values else None

    fields = {
        "author_id": f"wd:{qid}",
        "qid": qid,
        "source": "wikidata",
        "entity_type": entity_type,
        "name_es": labels.get("es", {}).get("value"),
        "name_en": labels.get("en", {}).get("value"),
        "description": (descriptions.get("es") or descriptions.get("en") or {}).get("value"),
        "gender": gender,
        **date_fields("birth", birth),
        **date_fields("death", death),
        "wikipedia_es": wikipedia_url(entity, "eswiki"),
        "wikipedia_en": wikipedia_url(entity, "enwiki"),
        "sitelinks": len(entity.get("sitelinks", {})),
        "viaf": first("P214"),
        "isni": first("P213"),
        "openlibrary_id": first("P648"),
        "bne_id": first("P950"),
        "source_revision": entity.get("lastrevid"),
        "retrieved_at": retrieved_at,
    }

    facts = []
    for prop, result in (("P569", birth), ("P570", death)):
        for value in result.values:
            facts.append(
                {
                    "property": prop,
                    "value": value.iso,
                    "precision": value.precision,
                    "rank": value.rank,
                    "calendar": value.calendar,
                    "source": "wikidata",
                    "retrieved_at": retrieved_at,
                }
            )

    def pairs(prop: str) -> list[tuple[str, str | None]]:
        return [(q, label_of(q)) for q in dict.fromkeys(item_ids(entity, prop))]

    return AuthorRecord(
        fields=fields,
        citizenships=[] if organization else pairs("P27"),
        languages=[] if organization else pairs("P1412"),
        pseudonyms=[] if organization else _strings(entity, "P742"),
        facts=facts,
        works=[
            (q, *((titles_of(q) if titles_of else None) or (None, None)))
            for q in ([] if organization else notable_work_ids(entity))
        ],
    )
