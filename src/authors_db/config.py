"""Static configuration: paths, marker lists and (later) matching thresholds."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SEED_PATH = ROOT / "data" / "input" / "authors_seed.csv"

# Seed classification. Keys are compared against ``name_key`` (casefolded, no accents,
# no punctuation), so "VV.AA." and "vv aa" are the same marker.
PLACEHOLDER_KEYS = frozenset(
    {
        "anonimo",
        "anonymous",
        "desconocido",
        "autor desconocido",
        "unknown",
        "unknown author",
        "vv aa",
        "various authors",
        "varios autores",
        "varios",
    }
)

ORGANIZATION_KEYS = frozenset(
    {
        "real academia espanola",
        "lonely planet",
    }
)

# Words that, inside a trailing parenthesis, denote the role of the person in the book.
ROLE_WORDS = frozenset(
    {
        "traductor",
        "traductora",
        "translator",
        "ilustrador",
        "ilustradora",
        "illustrator",
        "editor",
        "editora",
        "prologo",
        "prologuista",
        "compilador",
        "compiladora",
        "adaptador",
    }
)

# Leading honorifics that are not part of the label stored in Wikidata.
# "Dr." is deliberately absent: "Dr. Seuss" is the pen name itself.
LEADING_HONORIFICS = frozenset({"sir", "dame"})

# Tokens that join two authors written in the same row.
MULTI_AUTHOR_SEPARATORS = ("y", "and")
