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

# HTTP client
USER_AGENT = "authors-db/0.1 (+https://github.com/bucanero2010/authors-db)"
CACHE_DIR = ROOT / ".cache"
CACHE_NAME = CACHE_DIR / "http"
MIN_REQUEST_INTERVAL = 1.0  # seconds between real requests (Wikimedia etiquette)
MAX_RETRIES = 6
BACKOFF_BASE = 2.0  # seconds, doubled on every retry when no Retry-After is given
MAX_WAIT = 120.0  # cap for any single wait
MAXLAG = 5  # sent to the MediaWiki API so it can ask us to back off
