"""Source-agnostic candidate model."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

# Match tiers, best first.
T1_LABEL = "label"
T2_ALIAS = "alias"
T3_FUZZY = "fuzzy"
TIER_ORDER = {T1_LABEL: 1, T2_ALIAS: 2, T3_FUZZY: 3}

REJECT_TYPE = "type"
REJECT_OCCUPATION = "occupation"


@dataclass
class Candidate:
    source: str
    external_id: str  # QID for Wikidata
    label: str | None
    description: str | None
    sitelinks: int
    search_rank: int
    match_type: str | None  # label | alias | fuzzy | None (no tier reached)
    score: float
    eligible: bool
    reject_reason: str | None = None
    birth_year: int | None = None
    death_year: int | None = None
    instance_of: tuple[str, ...] = ()
    occupations: tuple[str, ...] = ()
    revision: int | None = None
    fuzzy_subset: bool = False  # T3 only: the query is a strict subset of the matched name
    entity: dict = field(default_factory=dict, repr=False, compare=False)

    @property
    def tier(self) -> int | None:
        return TIER_ORDER.get(self.match_type) if self.match_type else None

    @property
    def qid_number(self) -> int:
        digits = "".join(ch for ch in self.external_id if ch.isdigit())
        return int(digits) if digits else 0


class CandidateGenerator(Protocol):
    """Anything that can turn a seed name into candidates. Interchangeable per source."""

    source: str

    def candidates(self, name: str) -> list[Candidate]: ...
