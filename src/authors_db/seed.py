"""Load, normalize and classify the seed names."""

from __future__ import annotations

import csv
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from authors_db import config

PERSON = "person"
PLACEHOLDER = "placeholder"
ORGANIZATION = "organization"
MULTI_AUTHOR = "multi_author"
EMPTY = "empty"

_YEARS_RE = re.compile(r",?\s*(\d{3,4})\s*-\s*(\d{3,4})?\s*$")
_ROLE_RE = re.compile(r"\s*\(([^()]+)\)\s*$")
_INITIAL_RE = re.compile(r"\b([^\W\d_])\.(?=\S)")
_PUNCT_RE = re.compile(r"[^\w\s]|_", re.UNICODE)


@dataclass(frozen=True)
class SeedName:
    seed_id: int
    raw_name: str
    normalized_name: str
    name_key: str
    seed_class: str
    hint_years: tuple[int, int | None] | None = None
    role: str | None = None
    parts: tuple[str, ...] = ()

    @property
    def hint_years_text(self) -> str | None:
        if self.hint_years is None:
            return None
        birth, death = self.hint_years
        return f"{birth}-{death if death is not None else ''}"


def clean_text(text: str) -> str:
    """NFC-normalize, replace NBSP and collapse whitespace."""
    text = unicodedata.normalize("NFC", text).replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()


def strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def name_key(name: str) -> str:
    """Casefolded, accent-free, punctuation-free key used for matching and grouping."""
    text = strip_accents(clean_text(name)).casefold()
    text = _PUNCT_RE.sub(" ", text)
    tokens = text.split()
    while len(tokens) > 1 and tokens[0] in config.LEADING_HONORIFICS:
        tokens.pop(0)
    return " ".join(tokens)


def _spread_initials(text: str) -> str:
    """ "J.R.R. Tolkien" -> "J. R. R. Tolkien"."""
    return clean_text(_INITIAL_RE.sub(r"\1. ", text))


def _invert_comma(text: str) -> str:
    """ "Surname, Given" -> "Given Surname" (only when there is exactly one comma)."""
    if text.count(",") != 1:
        return text
    surname, given = (part.strip() for part in text.split(","))
    return f"{given} {surname}" if surname and given else text


def _fix_case(text: str) -> str:
    letters = [c for c in text if c.isalpha()]
    if len(letters) >= 4 and text.isupper():
        return text.title()
    return text


def normalize_name(raw: str) -> tuple[str, tuple[int, int | None] | None, str | None]:
    """Return (normalized name, hint years, role) for one raw seed value."""
    text = clean_text(raw)
    role = None
    match = _ROLE_RE.search(text)
    if match and strip_accents(match.group(1)).casefold() in config.ROLE_WORDS:
        role = strip_accents(match.group(1)).casefold()
        text = text[: match.start()].strip()
    years = None
    match = _YEARS_RE.search(text)
    if match:
        birth = int(match.group(1))
        death = int(match.group(2)) if match.group(2) else None
        years = (birth, death)
        text = text[: match.start()].strip()
    text = _invert_comma(text)
    if name_key(text) not in config.PLACEHOLDER_KEYS:
        text = _fix_case(text)
    text = _spread_initials(text)
    return text, years, role


def split_multi_author(name: str) -> tuple[str, ...]:
    """Split "A B y C D" into its authors; empty tuple when it is not a multi-author row."""
    separators = "|".join(re.escape(s) for s in config.MULTI_AUTHOR_SEPARATORS)
    pieces = re.split(rf"\s+(?:{separators})\s+", name, flags=re.IGNORECASE)
    if len(pieces) < 2 or any(len(p.split()) < 2 for p in pieces):
        return ()
    return tuple(pieces)


def classify(name: str, key: str) -> tuple[str, tuple[str, ...]]:
    if not key:
        return EMPTY, ()
    if key in config.PLACEHOLDER_KEYS:
        return PLACEHOLDER, ()
    if key in config.ORGANIZATION_KEYS:
        return ORGANIZATION, ()
    parts = split_multi_author(name)
    if parts:
        return MULTI_AUTHOR, parts
    return PERSON, ()


def parse_name(seed_id: int, raw: str) -> SeedName:
    normalized, years, role = normalize_name(raw)
    key = name_key(normalized)
    seed_class, parts = classify(normalized, key)
    return SeedName(seed_id, raw, normalized, key, seed_class, years, role, parts)


def load_seed(path: Path | str = config.SEED_PATH) -> list[SeedName]:
    """Read the seed CSV. Blank lines are kept as ``empty`` rows so ids stay stable."""
    with open(path, encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        next(reader)  # header
        return [parse_name(i, row[0] if row else "") for i, row in enumerate(reader, start=1)]
