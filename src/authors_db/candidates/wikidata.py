"""Wikidata candidate generator: search, fetch, eligibility and match tier."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from rapidfuzz import fuzz

from authors_db import config
from authors_db.candidates import base
from authors_db.seed import name_key

_YEAR_RE = re.compile(r"^([+-])(\d+)-")


class _Http:  # structural type, only for documentation
    def get_json(self, url: str, params: dict[str, Any] | None = None) -> Any: ...


def script_language(name: str) -> str | None:
    """Language code for the first non-Latin script found in the name, if any."""
    for char in name:
        if char.isalpha():
            prefix = unicodedata.name(char, "").split(" ")[0]
            if prefix in config.SCRIPT_LANGUAGES:
                return config.SCRIPT_LANGUAGES[prefix]
    return None


def claim_values(entity: dict, prop: str) -> list[dict]:
    """Claims of a property, deprecated ones dropped, preferred first (stable otherwise)."""
    claims = [c for c in entity.get("claims", {}).get(prop, []) if c.get("rank") != "deprecated"]
    return sorted(claims, key=lambda c: c.get("rank") != "preferred")


def item_ids(entity: dict, prop: str) -> tuple[str, ...]:
    out = []
    for claim in claim_values(entity, prop):
        snak = claim.get("mainsnak", {})
        if snak.get("snaktype") == "value":
            out.append(snak["datavalue"]["value"]["id"])
    return tuple(out)


def year_of(entity: dict, prop: str) -> int | None:
    """Year of the best birth/death claim (negative for BCE); None if unknown."""
    for claim in claim_values(entity, prop):
        snak = claim.get("mainsnak", {})
        if snak.get("snaktype") != "value":
            continue
        match = _YEAR_RE.match(snak["datavalue"]["value"]["time"])
        if match:
            year = int(match.group(2))
            return -year if match.group(1) == "-" else year
    return None


def eligibility(entity: dict) -> tuple[bool, str | None]:
    types = set(item_ids(entity, "P31"))
    if not types & config.ELIGIBLE_TYPES:
        return False, base.REJECT_TYPE
    if config.HUMAN in types and not set(item_ids(entity, "P106")) & set(
        config.WRITING_OCCUPATIONS
    ):
        return False, base.REJECT_OCCUPATION
    return True, None


_NICKNAME_RE = re.compile(r"[«“\"]([^»”\"]{2,})[»”\"]")


def quoted_nicknames(text: str) -> list[str]:
    return _NICKNAME_RE.findall(text)


def match_tier(query_key: str, labels: list[str], aliases: list[str]) -> tuple[str | None, float]:
    """Return (tier, score) comparing the normalized query with labels and aliases."""
    label_keys = {name_key(x) for x in labels}
    # A nickname in quotes inside a name ("Leopoldo Alas «Clarín»") is an exact alias.
    alias_keys = {name_key(x) for x in aliases} | {
        name_key(nick) for text in (*labels, *aliases) for nick in quoted_nicknames(text)
    }
    if query_key in label_keys:
        return base.T1_LABEL, 100.0
    if query_key in alias_keys:
        return base.T2_ALIAS, 100.0
    best, _ = _best_fuzzy(query_key, label_keys | alias_keys)
    if best >= config.FUZZY_THRESHOLD:
        return base.T3_FUZZY, float(best)
    return None, float(best)


def _best_fuzzy(query_key: str, keys: set[str]) -> tuple[float, str | None]:
    """Best token_set_ratio and the name that produced it."""
    query_tokens = set(query_key.split())
    best, best_key = 0.0, None
    for key in sorted(keys):
        # token_set_ratio is 100 whenever one side's tokens contain the other's. A shorter
        # alias contained in the query ("Cela" for "Cela Conde") does not identify it.
        if not key or set(key.split()) < query_tokens:
            continue
        score = fuzz.token_set_ratio(query_key, key)
        if score > best:
            best, best_key = score, key
    return float(best), best_key


def is_strict_subset(query_key: str, labels: list[str], aliases: list[str]) -> bool:
    """True when the best fuzzy name contains every query token plus more ("Machado" ->
    "Antonio Machado"): a partial name, not an identification."""
    _, key = _best_fuzzy(query_key, {name_key(x) for x in (*labels, *aliases)})
    return key is not None and set(query_key.split()) < set(key.split())


def search_tier(query_key: str, hit: dict, languages: tuple[str, ...] | None = None) -> str | None:
    """Tier implied by a wbsearchentities hit whose matched text equals the query exactly.

    The API matches terms in any language, so this catches labels and aliases in languages
    we do not download (e.g. "Mary Wollstonecraft Godwin" is an alias of Mary Shelley). With
    `languages`, only hits whose `match.language` is in that set are used.
    """
    match = hit.get("match", {})
    if languages is not None and match.get("language") not in languages:
        return None
    if (
        match.get("type") in (base.T1_LABEL, base.T2_ALIAS)
        and name_key(match.get("text", "")) == query_key
    ):
        return match["type"]
    return None


def _better(a: str | None, b: str | None) -> str | None:
    options = [t for t in (a, b) if t]
    return min(options, key=lambda t: base.TIER_ORDER[t]) if options else None


_DROPPED_CLAIM_KEYS = {"references", "qualifiers", "qualifiers-order"}


def _homonym_heavy(candidates: list[base.Candidate]) -> bool:
    exact_ineligible = [c for c in candidates if not c.eligible and c.match_type is not None
                        and c.tier <= base.TIER_ORDER[base.T2_ALIAS]]  # fmt: skip
    return len(exact_ineligible) >= config.HOMONYM_HEAVY_MIN


def _slim(entity: dict) -> dict:
    """Keep only the claims we use, without references and qualifiers."""
    claims = {
        prop: [{k: v for k, v in claim.items() if k not in _DROPPED_CLAIM_KEYS} for claim in values]
        for prop, values in entity.get("claims", {}).items()
        if prop in config.KEPT_PROPERTIES
    }
    return {**{k: v for k, v in entity.items() if k != "claims"}, "claims": claims}


class WikidataGenerator:
    source = "wikidata"

    def __init__(self, http: _Http) -> None:
        self.http = http

    # -- API calls ---------------------------------------------------------------------
    def _api(self, **params: Any) -> Any:
        return self.http.get_json(
            config.WIKIDATA_API, {**params, "format": "json", "maxlag": config.MAXLAG}
        )

    def _search(self, name: str, language: str, limit: int = config.SEARCH_LIMIT) -> list[dict]:
        data = self._api(
            action="wbsearchentities",
            search=name,
            language=language,
            uselang=language,
            type="item",
            limit=limit,
        )
        return data.get("search", [])

    def _fallback_search(self, name: str, limit: int = config.SEARCH_LIMIT) -> list[str]:
        types = "|".join(f"P31={q}" for q in sorted(config.ELIGIBLE_TYPES))
        data = self._api(
            action="query",
            list="search",
            srsearch=f"{name} haswbstatement:{types}",
            srnamespace=0,
            srlimit=limit,
        )
        return [hit["title"] for hit in data.get("query", {}).get("search", [])]

    def fetch_entities(self, ids: list[str], languages: tuple[str, ...]) -> dict[str, dict]:
        """wbgetentities in batches; returns {resolved id: slim entity} (redirects followed)."""
        entities: dict[str, dict] = {}
        for start in range(0, len(ids), config.ENTITY_BATCH):
            batch = ids[start : start + config.ENTITY_BATCH]
            data = self._api(
                action="wbgetentities",
                ids="|".join(batch),
                props="info|labels|aliases|descriptions|sitelinks|claims",
                languages="|".join(languages),
            )
            fetched_at = getattr(self.http, "last_fetched_at", None)
            for key, entity in data.get("entities", {}).items():
                if "missing" in entity:
                    continue
                slim = _slim(entity)
                slim["_retrieved_at"] = fetched_at
                entities[entity.get("id", key)] = slim
        return entities

    # -- candidate building ------------------------------------------------------------
    def _build(
        self,
        query_key: str,
        entity: dict,
        rank: int,
        languages: tuple[str, ...],
        hinted_tier: str | None,
    ) -> base.Candidate:
        labels = [entity.get("labels", {}).get(lang, {}).get("value") for lang in languages]
        labels = [x for x in labels if x]
        aliases = [
            a["value"] for lang in languages for a in entity.get("aliases", {}).get(lang, [])
        ]
        tier, score = match_tier(query_key, labels, aliases)
        if hinted_tier and _better(tier, hinted_tier) != tier:
            tier, score = hinted_tier, 100.0
        eligible, reason = eligibility(entity)
        description = next(
            (
                entity["descriptions"][lang]["value"]
                for lang in languages
                if lang in entity.get("descriptions", {})
            ),
            None,
        )
        return base.Candidate(
            source=self.source,
            external_id=entity["id"],
            label=labels[0] if labels else None,
            description=description,
            sitelinks=len(entity.get("sitelinks", {})),
            search_rank=rank,
            match_type=tier,
            score=score,
            eligible=eligible,
            reject_reason=reason,
            birth_year=year_of(entity, "P569"),
            death_year=year_of(entity, "P570"),
            instance_of=item_ids(entity, "P31"),
            occupations=item_ids(entity, "P106"),
            revision=entity.get("lastrevid"),
            fuzzy_subset=tier == base.T3_FUZZY and is_strict_subset(query_key, labels, aliases),
            entity=entity,
        )

    def fetch_labels(self, ids: list[str]) -> dict[str, str]:
        """Labels (es, falling back to en) for referenced items such as countries."""
        labels: dict[str, str] = {}
        unique = sorted(set(ids))
        for start in range(0, len(unique), config.ENTITY_BATCH):
            data = self._api(
                action="wbgetentities",
                ids="|".join(unique[start : start + config.ENTITY_BATCH]),
                props="labels",
                languages="|".join(config.SEARCH_LANGUAGES),
            )
            for key, entity in data.get("entities", {}).items():
                found = entity.get("labels", {})
                for lang in config.SEARCH_LANGUAGES:
                    if lang in found:
                        labels[key] = found[lang]["value"]
                        break
        return labels

    def fetch_titles(self, ids: list[str]) -> dict[str, tuple[str | None, str | None]]:
        """(es, en) labels of works; either may be missing."""
        titles: dict[str, tuple[str | None, str | None]] = {}
        unique = sorted(set(ids))
        for start in range(0, len(unique), config.ENTITY_BATCH):
            data = self._api(
                action="wbgetentities",
                ids="|".join(unique[start : start + config.ENTITY_BATCH]),
                props="labels",
                languages="es|en",
            )
            for key, entity in data.get("entities", {}).items():
                found = entity.get("labels", {})
                titles[key] = (
                    found.get("es", {}).get("value"),
                    found.get("en", {}).get("value"),
                )
        return titles

    def candidate_by_id(self, qid: str, name: str) -> base.Candidate | None:
        """Fetch one entity (used by overrides). None if missing or redirected elsewhere."""
        languages = config.SEARCH_LANGUAGES
        entity = self.fetch_entities([qid], languages).get(qid)
        if entity is None:
            return None
        return self._build(name_key(name), entity, 0, languages, None)

    def candidates(self, name: str) -> list[base.Candidate]:
        query_key = name_key(name)
        single = len(query_key.split()) == 1
        limit = config.SEARCH_LIMIT_WIDE if single else config.SEARCH_LIMIT
        built = self._collect(name, query_key, limit, single)
        # Queries crowded by non-eligible homonyms (places, surnames, works: "Santa Teresa")
        # push the real authors out of a 10-result page: search again with a wider page.
        if limit < config.SEARCH_LIMIT_WIDE and _homonym_heavy(built):
            built = self._collect(name, query_key, config.SEARCH_LIMIT_WIDE, single)
        return built

    def _organization_ids(self, entities: dict[str, dict]) -> set[str]:
        """Items whose P31 types reach `config.ORGANIZATION` through P279 (subclass of)."""
        types = {qid: set(item_ids(entity, "P31")) for qid, entity in entities.items()}
        parents: dict[str, set[str]] = {}
        frontier = set().union(*types.values()) if types else set()
        for _ in range(config.ORGANIZATION_ANCESTOR_DEPTH):
            frontier -= parents.keys()
            if not frontier:
                break
            ids = sorted(frontier)
            for start in range(0, len(ids), config.ENTITY_BATCH):
                data = self._api(
                    action="wbgetentities",
                    ids="|".join(ids[start : start + config.ENTITY_BATCH]),
                    props="claims",
                )
                for key, entity in data.get("entities", {}).items():
                    parents[entity.get("id", key)] = set(item_ids(entity, "P279"))
            frontier = set().union(*(parents.get(q, set()) for q in frontier)) - parents.keys()

        def reaches_organization(qid: str, seen: frozenset = frozenset()) -> bool:
            if qid == config.ORGANIZATION:
                return True
            return any(
                reaches_organization(parent, seen | {qid})
                for parent in parents.get(qid, ())
                if parent not in seen
            )

        return {qid for qid, own in types.items() if any(reaches_organization(t) for t in own)}

    def organization_candidates(self, name: str) -> list[base.Candidate]:
        """Candidates for a corporate author: organizations with an exact label or alias."""
        query_key = name_key(name)
        ordered: list[str] = []
        hints: dict[str, str | None] = {}
        for language in config.SEARCH_LANGUAGES:
            for hit in self._search(name, language, config.SEARCH_LIMIT):
                if hit["id"] not in ordered:
                    ordered.append(hit["id"])
                hints[hit["id"]] = _better(
                    hints.get(hit["id"]), search_tier(query_key, hit, config.SEARCH_LANGUAGES)
                )
        entities = self.fetch_entities(ordered, config.SEARCH_LANGUAGES) if ordered else {}
        built = self._rank(query_key, entities, ordered, config.SEARCH_LANGUAGES, hints)
        organizations = self._organization_ids(entities)
        for cand in built:
            if cand.external_id in organizations:
                cand.eligible, cand.reject_reason = True, None
                cand.entity = {**cand.entity, "is_organization": True}
            else:
                cand.eligible, cand.reject_reason = False, base.REJECT_TYPE
        return built

    def _collect(self, name: str, query_key: str, limit: int, single: bool) -> list[base.Candidate]:
        extra = script_language(name)
        search_languages = (*config.SEARCH_LANGUAGES, *([extra] if extra else []))
        ordered: list[str] = []
        hints: dict[str, str | None] = {}  # hints from searched/multilingual matches
        foreign: dict[str, str | None] = {}  # hints from any other language
        trusted = (*search_languages, *config.TRUSTED_HINT_LANGUAGES)
        for language in search_languages:
            for hit in self._search(name, language, limit):
                if hit["id"] not in ordered:
                    ordered.append(hit["id"])
                hints[hit["id"]] = _better(
                    hints.get(hit["id"]), search_tier(query_key, hit, trusted)
                )
                foreign[hit["id"]] = _better(foreign.get(hit["id"]), search_tier(query_key, hit))
        entities = self.fetch_entities(ordered, search_languages) if ordered else {}
        built = self._rank(query_key, entities, ordered, search_languages, hints)
        # A hint from an unsearched language (e.g. Thomas Hardy labelled "Thomas Mann" in
        # `hif`) is stray evidence: it is ignored when a different eligible candidate already
        # matches exactly through the searched languages. Otherwise it stands ("Ernesto Che
        # Guevara" is a label only in `jv`).
        local = {
            c.external_id
            for c in built
            if c.eligible and c.match_type in (base.T1_LABEL, base.T2_ALIAS)
        }
        merged = {
            qid: _better(
                hints.get(qid),
                foreign.get(qid) if not (local - {qid}) else None,
            )
            for qid in ordered
        }
        built = self._rank(query_key, entities, ordered, search_languages, merged)

        # The fallback search only returns items typed as eligible. It runs when nothing
        # eligible was found and always for one-word queries, where the plain search is
        # crowded by places, surnames and works ("Machado" does not surface Manuel Machado).
        if single or not any(c.eligible for c in built):
            extra_ids = [q for q in self._fallback_search(name, limit) if q not in ordered]
            if extra_ids:
                more = self.fetch_entities(extra_ids, search_languages)
                built += self._rank(
                    query_key, more, extra_ids, search_languages, {}, offset=len(built)
                )
        return built

    def _rank(
        self,
        query_key: str,
        entities: dict[str, dict],
        ordered: list[str],
        languages: tuple[str, ...],
        hints: dict[str, str | None],
        offset: int = 0,
    ) -> list[base.Candidate]:
        out = []
        seen: set[str] = set()
        for position, qid in enumerate(ordered, start=1):
            entity = entities.get(qid)
            if entity is None or entity["id"] in seen:
                continue
            seen.add(entity["id"])
            out.append(self._build(query_key, entity, offset + position, languages, hints.get(qid)))
        return out
