"""Pure decision rules: from candidates to matched / ambiguous / not_found, with a reason."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from authors_db import config
from authors_db.candidates.base import T1_LABEL, T2_ALIAS, T3_FUZZY, TIER_ORDER, Candidate

MATCHED = "matched"
AMBIGUOUS = "ambiguous"
NOT_FOUND = "not_found"
NOT_AN_AUTHOR = "not_an_author"

HIGH, MEDIUM, LOW = "high", "medium", "low"

# Reason codes (resolutions.reason). The last three are additions to the delta's list.
UNIQUE_LABEL = "unique_label"
UNIQUE_ALIAS = "unique_alias"
UNIQUE_FUZZY = "unique_fuzzy"
NOTABILITY_MARGIN = "notability_margin"
GIVEN_NAME_VARIANT = "given_name_variant"
MULTIPLE_ELIGIBLE = "multiple_eligible"
SINGLE_TOKEN_NONUNIQUE = "single_token_nonunique"
FUZZY_SUBSET = "fuzzy_subset"
NOTABLE_INELIGIBLE_HOMONYM = "notable_ineligible_homonym"
YEAR_HINT_MISMATCH = "year_hint_mismatch"
NO_CANDIDATES = "no_candidates"
OVERRIDE = "override"
SEED_CLASS_NOT_AUTHOR = "seed_class_not_author"
REASONS = (
    UNIQUE_LABEL, UNIQUE_ALIAS, UNIQUE_FUZZY, NOTABILITY_MARGIN, GIVEN_NAME_VARIANT,
    MULTIPLE_ELIGIBLE, SINGLE_TOKEN_NONUNIQUE, FUZZY_SUBSET, NOTABLE_INELIGIBLE_HOMONYM,
    YEAR_HINT_MISMATCH, NO_CANDIDATES, OVERRIDE, SEED_CLASS_NOT_AUTHOR,
)  # fmt: skip


@dataclass
class Decision:
    status: str
    reason: str
    selected: Candidate | None = None
    source: str | None = None
    match_type: str | None = None
    confidence: str | None = None
    candidates: list[Candidate] = field(default_factory=list)  # ranked, to be stored
    n_candidates: int = 0
    n_eligible_found: int = 0
    detail: str = ""
    decided_by: str = "rules"
    rules_status: str | None = None  # status given by the rules before an override changed it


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


def decide(
    candidates: list[Candidate],
    hint_years: tuple[int, int | None] | None = None,
    single_token: bool = False,
) -> Decision:
    """Apply the matching rules. Pure: no I/O, same input, same output.

    Tiers: T1 exact label > T2 exact alias > T3 fuzzy. Among the eligible candidates of the
    best tier: a unique one is accepted; several are accepted only with a notability margin
    (`config.MARGIN_RATIOS`: T1 2x, T2 5x, one-word T1 10x, one-word T2 5x). T3 never uses it.
    """
    eligible = sorted((c for c in candidates if c.eligible and c.tier is not None), key=_sort_key)
    base = {
        "candidates": stored_candidates(candidates),
        "n_candidates": len(candidates),
        "n_eligible_found": len(eligible),
    }
    if not eligible:
        return Decision(
            NOT_FOUND, NO_CANDIDATES, detail="no eligible candidate with a name match", **base
        )

    best_tier = min(c.tier for c in eligible)
    pool = [c for c in eligible if c.tier == best_tier]
    if hint_years is not None:
        consistent = [c for c in pool if years_consistent(c, hint_years) is True]
        if consistent:
            pool = consistent

    def ambiguous(reason: str, detail: str) -> Decision:
        return Decision(AMBIGUOUS, reason, source=pool[0].source, detail=detail, **base)

    chosen = pool[0]
    detail = f"tier {chosen.match_type}, pool of {len(pool)}"
    if best_tier == TIER_ORDER[T3_FUZZY]:
        if single_token:
            return ambiguous(SINGLE_TOKEN_NONUNIQUE, "one-word query matched only fuzzily")
        if len(pool) > 1:
            reason = FUZZY_SUBSET if any(c.fuzzy_subset for c in pool) else MULTIPLE_ELIGIBLE
            return ambiguous(reason, "several fuzzy candidates, no notability margin for T3")
        reason, confidence = UNIQUE_FUZZY, MEDIUM
    else:
        tier_name = T1_LABEL if best_tier == TIER_ORDER[T1_LABEL] else T2_ALIAS
        required = config.MARGIN_RATIOS[(tier_name, single_token)]
        everyone_else = [c for c in eligible if c is not chosen]
        # Who the winner must beat: an exact label (T1) is an identification on its own and
        # only competes with other T1 candidates, so fuzzy rivals never count against it
        # (exact precedence). An exact alias (T2) also has to beat every other eligible
        # candidate, fuzzy ones included, because aliases are shared by namesakes and relatives.
        wide = tier_name == T2_ALIAS
        rivals = everyone_else if wide else pool[1:]
        if not rivals:
            reason = UNIQUE_LABEL if tier_name == T1_LABEL else UNIQUE_ALIAS
            confidence = MEDIUM if (single_token and tier_name == T2_ALIAS) else HIGH
        else:
            top = max(rivals, key=lambda c: c.sitelinks)
            observed = chosen.sitelinks / top.sitelinks if top.sitelinks else float("inf")
            if chosen.sitelinks > top.sitelinks and observed >= required:
                reason, confidence = NOTABILITY_MARGIN, MEDIUM
                detail = (
                    f"ratio={observed:.1f} (required {required}x for "
                    f"{'one-word ' if single_token else ''}{tier_name}) over {top.external_id}"
                )
            else:
                return ambiguous(
                    SINGLE_TOKEN_NONUNIQUE if single_token else MULTIPLE_ELIGIBLE,
                    f"ratio={observed:.1f} below the required {required}x over {top.external_id}",
                )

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
        return ambiguous(
            NOTABLE_INELIGIBLE_HOMONYM,
            f"non-eligible exact namesake {rival.external_id} is far more notable",
        )
    if years_consistent(chosen, hint_years) is False:
        return ambiguous(YEAR_HINT_MISMATCH, "seed years do not match the candidate")

    if chosen.source != "wikidata":
        confidence = LOW
    return Decision(
        MATCHED,
        reason,
        selected=chosen,
        source=chosen.source,
        match_type=chosen.match_type,
        confidence=confidence,
        detail=detail,
        **base,
    )
