"""Pure decision rules: from ranked candidates to matched / ambiguous / not_found."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from authors_db import config
from authors_db.candidates.base import T1_LABEL, T2_ALIAS, Candidate

MATCHED = "matched"
AMBIGUOUS = "ambiguous"
NOT_FOUND = "not_found"
NOT_AN_AUTHOR = "not_an_author"

HIGH, MEDIUM, LOW = "high", "medium", "low"


@dataclass
class Decision:
    status: str
    selected: Candidate | None = None
    source: str | None = None
    match_type: str | None = None
    confidence: str | None = None
    candidates: list[Candidate] = field(default_factory=list)  # ranked, to be stored
    n_candidates: int = 0
    n_eligible_found: int = 0
    reason: str = ""
    decided_by: str = "rules"


def _sort_key(candidate: Candidate) -> tuple:
    tier = candidate.tier if candidate.tier is not None else 9
    return (tier, -candidate.sitelinks, candidate.qid_number)


def years_consistent(candidate: Candidate, hint: tuple[int, int | None] | None) -> bool | None:
    """True/False when the seed years can be checked against the candidate, None otherwise."""
    if hint is None:
        return None
    birth, death = hint
    checks = []
    if candidate.birth_year is not None:
        checks.append(abs(candidate.birth_year - birth) <= config.YEAR_TOLERANCE)
    if death is not None and candidate.death_year is not None:
        checks.append(abs(candidate.death_year - death) <= config.YEAR_TOLERANCE)
    return all(checks) if checks else None


def stored_candidates(candidates: Iterable[Candidate]) -> list[Candidate]:
    """Every eligible candidate with a name match (best first), then at most
    MAX_STORED_INELIGIBLE ineligible ones, exact-label matches first."""
    matched = [c for c in candidates if c.tier is not None]
    eligible = sorted((c for c in matched if c.eligible), key=_sort_key)
    ineligible = sorted((c for c in matched if not c.eligible), key=_sort_key)
    return eligible + ineligible[: config.MAX_STORED_INELIGIBLE]


def _confidence(candidate: Candidate, pool_size: int) -> str:
    if candidate.source != "wikidata":
        return LOW
    if candidate.match_type == T1_LABEL:
        return HIGH
    if candidate.match_type == T2_ALIAS:
        return HIGH if pool_size == 1 else MEDIUM
    return MEDIUM


def decide(
    candidates: list[Candidate], hint_years: tuple[int, int | None] | None = None
) -> Decision:
    """Apply the matching rules of the plan. Pure: no I/O, same input, same output."""
    stored = stored_candidates(candidates)
    tiered = [c for c in candidates if c.eligible and c.tier is not None]
    base = {
        "candidates": stored,
        "n_candidates": len(candidates),
        "n_eligible_found": len(tiered),
    }

    if not tiered:
        return Decision(NOT_FOUND, reason="no eligible candidate with a name match", **base)

    best_tier = min(c.tier for c in tiered)
    pool = sorted((c for c in tiered if c.tier == best_tier), key=_sort_key)

    if hint_years is not None:
        consistent = [c for c in pool if years_consistent(c, hint_years) is True]
        if consistent:
            pool = consistent

    eligible_count = sum(c.eligible for c in candidates)

    def ambiguous(reason: str) -> Decision:
        # An ambiguous row must offer at least two eligible candidates to choose from. With
        # a single one there is nothing to review, so the row stays unresolved instead.
        if eligible_count < 2:
            return Decision(NOT_FOUND, reason=f"{reason}; only one eligible candidate", **base)
        return Decision(AMBIGUOUS, source=pool[0].source, reason=reason, **base)

    if len(pool) > 1:
        first, second = pool[0], pool[1]
        if not (
            first.sitelinks > second.sitelinks
            and first.sitelinks >= config.MARGIN_RATIO * second.sitelinks
        ):
            return ambiguous("several eligible candidates without a clear notoriety margin")
    chosen = pool[0]

    rival = next(
        (
            c
            for c in candidates
            if not c.eligible
            and c.match_type == T1_LABEL
            and c.sitelinks >= config.NOTORIETY_RATIO * max(chosen.sitelinks, 1)
        ),
        None,
    )
    if rival is not None:
        return ambiguous(f"non-eligible exact namesake {rival.external_id} is far more notable")

    if years_consistent(chosen, hint_years) is False:
        return ambiguous("seed years do not match the candidate's birth/death")

    return Decision(
        MATCHED,
        selected=chosen,
        source=chosen.source,
        match_type=chosen.match_type,
        confidence=_confidence(chosen, len(pool)),
        reason=f"tier {chosen.match_type}, pool of {len(pool)}",
        **base,
    )
