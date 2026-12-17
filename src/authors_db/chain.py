"""Source chain: seed row -> resolutions, with preprocessing classes and overrides."""

from __future__ import annotations

import logging
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field

from authors_db import config, seed
from authors_db import overrides as ov
from authors_db.candidates.base import T1_LABEL, T2_ALIAS, Candidate, CandidateGenerator
from authors_db.decide import (
    AMBIGUOUS,
    GIVEN_NAME_VARIANT,
    HIGH,
    MATCHED,
    MEDIUM,
    NO_CANDIDATES,
    NOT_AN_AUTHOR,
    NOT_FOUND,
    OVERRIDE,
    SEED_CLASS_NOT_AUTHOR,
    Decision,
    decide,
    stored_candidates,
)

log = logging.getLogger(__name__)

LOW_CONFIDENCE_SOURCES = ("openlibrary", "viaf")


@dataclass
class Resolution:
    seed_id: int
    part_no: int
    name: str
    name_key: str
    decision: Decision
    override: ov.Override | None = None


@dataclass
class OverrideReport:
    applied: Counter = field(default_factory=Counter)
    stale: list[str] = field(default_factory=list)


def _not_an_author(reason: str) -> Decision:
    return Decision(NOT_AN_AUTHOR, SEED_CLASS_NOT_AUTHOR, detail=reason)


def _lookup_selected(
    generators: Sequence[CandidateGenerator], name: str, qid: str, candidates: list[Candidate]
) -> Candidate | None:
    found = next((c for c in candidates if c.external_id == qid), None)
    if found is not None:
        return found
    for generator in generators:
        fetch = getattr(generator, "candidate_by_id", None)
        if fetch is not None:
            found = fetch(qid, name)
            if found is not None:
                return found
    return None


def apply_override(
    decision: Decision,
    candidates: list[Candidate],
    hint_years,
    single_token: bool,
    override_list: list[ov.Override],
    generators: Sequence[CandidateGenerator],
    name: str,
    report: OverrideReport,
) -> tuple[Decision, ov.Override | None]:
    """Re-apply reviewed overrides on top of the rule-based decision."""
    applied: ov.Override | None = None
    rejected = {o.qid for o in override_list if o.action == ov.REJECT}
    if rejected:
        present = {c.external_id for c in candidates}
        for qid in sorted(rejected - present):
            report.stale.append(f"reject {qid}: not among the candidates")
        candidates = [c for c in candidates if c.external_id not in rejected]
        decision = decide(candidates, hint_years, single_token)
        for o in override_list:
            if o.action == ov.REJECT and o.qid in present:
                report.applied[ov.REJECT] += 1
                applied = o

    for o in override_list:
        if o.action == ov.NOT_AN_AUTHOR:
            report.applied[ov.NOT_AN_AUTHOR] += 1
            return (
                Decision(
                    NOT_AN_AUTHOR,
                    OVERRIDE,
                    detail=o.reason,
                    decided_by="override",
                    candidates=decision.candidates,
                    n_candidates=decision.n_candidates,
                ),
                o,
            )
        if o.action == ov.SELECT:
            target = _lookup_selected(generators, name, o.qid, candidates)
            if target is None or not target.eligible:
                report.stale.append(f"select {o.qid}: redirected, missing or not eligible")
                continue
            report.applied[ov.SELECT] += 1
            shown = stored_candidates(candidates)
            if target not in shown:
                shown = [target, *shown[:-1]]
            return (
                Decision(
                    MATCHED,
                    OVERRIDE,
                    selected=target,
                    source="override",
                    match_type="override",
                    confidence=HIGH,
                    candidates=shown,
                    n_candidates=max(decision.n_candidates, len(shown)),
                    n_eligible_found=sum(1 for c in shown if c.eligible),
                    detail=o.reason,
                    decided_by="override",
                ),
                o,
            )
    return decision, applied


def given_name_variants(name: str) -> list[str]:
    """Name with its leading Spanish given name replaced by its original/English forms."""
    tokens = name.split()
    keys = [seed.name_key(t) for t in tokens]
    variants = []
    for size in (2, 1):  # "Juan Jacobo" before "Juan"
        if len(tokens) > size and " ".join(keys[:size]) in config.GIVEN_NAME_EXONYMS:
            for exonym in config.GIVEN_NAME_EXONYMS[" ".join(keys[:size])]:
                variants.append(" ".join([exonym, *tokens[size:]]))
            break
    return variants


def _variant_decision(
    name: str, hint_years, generators: Sequence[CandidateGenerator]
) -> tuple[Decision, list[Candidate]] | None:
    """Retry with exonym given names. Accepted only as a T1/T2 match, capped at T2/medium."""
    for variant in given_name_variants(name):
        for generator in generators:
            candidates = generator.candidates(variant)
            decision = decide(candidates, hint_years, single_token=False)
            if decision.status == MATCHED and decision.match_type in (T1_LABEL, T2_ALIAS):
                decision.match_type = T2_ALIAS
                decision.confidence = MEDIUM
                decision.reason = GIVEN_NAME_VARIANT
                decision.detail = f"matched via given-name variant {variant!r}"
                return decision, candidates
    return None


def resolve_name(
    name: str,
    hint_years,
    generators: Sequence[CandidateGenerator],
) -> tuple[Decision, list[Candidate]]:
    """Run the chain for one name. An ambiguous row never falls through to a later source."""
    last = Decision(NOT_FOUND, NO_CANDIDATES, detail="no sources")
    all_candidates: list[Candidate] = []
    single_token = len(seed.name_key(name).split()) == 1
    for generator in generators:
        candidates = generator.candidates(name)
        decision = decide(candidates, hint_years, single_token)
        if decision.status in (MATCHED, AMBIGUOUS):
            if decision.selected and generator.source in LOW_CONFIDENCE_SOURCES:
                decision.confidence = "low"
            return decision, candidates
        if not all_candidates:
            last, all_candidates = decision, candidates
    if last.status == NOT_FOUND and last.n_eligible_found == 0:
        variant = _variant_decision(name, hint_years, generators)
        if variant is not None:
            return variant
    return last, all_candidates


def _resolve_organization(
    row: seed.SeedName, generators: Sequence[CandidateGenerator]
) -> Resolution:
    """A corporate author gets a record when Wikidata has a matching organization."""
    for generator in generators:
        finder = getattr(generator, "organization_candidates", None)
        if finder is None:
            continue
        decision = decide(finder(row.normalized_name), None, len(row.name_key.split()) == 1)
        if decision.status == MATCHED:
            return Resolution(row.seed_id, 0, row.normalized_name, row.name_key, decision)
    decision = _not_an_author(f"seed class {row.seed_class}, no matching organization")
    return Resolution(row.seed_id, 0, row.normalized_name, row.name_key, decision)


def resolve_row(
    row: seed.SeedName,
    generators: Sequence[CandidateGenerator],
    overrides: dict[str, list[ov.Override]] | None = None,
    report: OverrideReport | None = None,
) -> list[Resolution]:
    overrides = overrides or {}
    report = report if report is not None else OverrideReport()

    if row.seed_class == seed.EMPTY:
        return [Resolution(row.seed_id, 0, "", "", _not_an_author("empty row"))]
    if row.seed_class == seed.ORGANIZATION:
        return [_resolve_organization(row, generators)]
    if row.seed_class == seed.PLACEHOLDER:
        decision = _not_an_author(f"seed class {row.seed_class}")
        return [Resolution(row.seed_id, 0, row.normalized_name, row.name_key, decision)]

    if row.seed_class == seed.MULTI_AUTHOR:
        units = [(i, seed.parse_name(row.seed_id, part)) for i, part in enumerate(row.parts, 1)]
    else:
        units = [(0, row)]

    resolutions = []
    for part_no, unit in units:
        decision, candidates = resolve_name(unit.normalized_name, unit.hint_years, generators)
        override = None
        if unit.name_key in overrides:
            rules_status = decision.status
            decision, override = apply_override(
                decision,
                candidates,
                unit.hint_years,
                len(unit.name_key.split()) == 1,
                overrides[unit.name_key],
                generators,
                unit.normalized_name,
                report,
            )
            if override is not None:
                decision.rules_status = rules_status
        resolutions.append(
            Resolution(
                row.seed_id, part_no, unit.normalized_name, unit.name_key, decision, override
            )
        )
    return resolutions
