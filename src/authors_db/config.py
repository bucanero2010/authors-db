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

# Wikidata
WIKIDATA_API = "https://www.wikidata.org/w/api.php"
SEARCH_LANGUAGES = ("es", "en")
# Search-hit hints in these languages are always trusted; "mul" is Wikidata's multilingual code.
# Hints in any other language are only a fallback (see WikidataGenerator._collect).
TRUSTED_HINT_LANGUAGES = ("mul",)
SEARCH_LIMIT = 10
SEARCH_LIMIT_WIDE = 20  # one-word queries ("Brontë") and homonym-heavy ones
HOMONYM_HEAVY_MIN = 3  # exact-name non-eligible results that trigger a wide re-search
ENTITY_BATCH = 50
# Extra search/label language chosen from the script of the seed name.
SCRIPT_LANGUAGES = {
    "CYRILLIC": "ru",
    "GREEK": "el",
    "ARABIC": "ar",
    "HEBREW": "he",
    "CJK": "zh",
    "HIRAGANA": "ja",
    "KATAKANA": "ja",
    "HANGUL": "ko",
}
FUZZY_THRESHOLD = 90  # rapidfuzz token_set_ratio, tier T3

# Entity types accepted as "author". Verified against Wikidata labels on 2026-12-17.
HUMAN = "Q5"  # human
PSEUDONYM_TYPES = {
    "Q61002": "pseudonym",
    "Q127843": "literary pseudonym",
    "Q16017119": "collective pseudonym",
    "Q19913602": "house name",  # e.g. Ellery Queen, Carolyn Keene, Franklin W. Dixon
    "Q1136342": "heteronym",  # e.g. Alvaro de Campos
}
ELIGIBLE_TYPES = frozenset({HUMAN, *PSEUDONYM_TYPES})

# Corporate authors (seed class `organization`): an item counts as an organization when its
# P31 types reach this class through P279 (subclass of), up to this many levels.
ORGANIZATION = "Q43229"
ORGANIZATION_ANCESTOR_DEPTH = 6

# Writing-related occupations (P106). A human needs at least one of them.
# Verified against Wikidata labels on 2026-12-17.
WRITING_OCCUPATIONS = {
    "Q36180": "writer",
    "Q6625963": "novelist",
    "Q49757": "poet",
    "Q214917": "playwright",
    "Q482980": "author",
    "Q11774202": "essayist",
    "Q4964182": "philosopher",
    "Q1930187": "journalist",
    "Q201788": "historian",
    "Q333634": "translator",
    "Q28389": "screenwriter",
    "Q18844224": "science fiction writer",
    "Q4853732": "children's writer",
    "Q15949613": "short story writer",
    "Q10297252": "crime fiction writer",
    "Q4263842": "literary critic",
    "Q15980158": "non-fiction writer",
    "Q12144794": "prose writer",
    "Q11774156": "memoirist",
    "Q1086863": "columnist",
    "Q18939491": "diarist",
}

# Properties kept from each Wikidata entity (the rest of the claims are dropped).
KEPT_PROPERTIES = (
    "P31", "P106", "P21", "P569", "P570", "P27", "P1412", "P742",
    "P214", "P213", "P648", "P950", "P800",
)  # fmt: skip

# Decision rules (see docs/decisions.md)
# Notability margin: sitelinks the winner needs over the strongest rival, by match type
# and by whether the query has one word or several. T3 (fuzzy) is never accepted by margin.
# These values come from the iteration-3 decision and are not tuned on the seed output.
MARGIN_RATIOS = {
    ("label", False): 2,  # T1, several words
    ("alias", False): 5,  # T2 exact alias
    ("label", True): 10,  # T1, one word (Voltaire, Petrarca, Eurípides, Safo, Heródoto)
    ("alias", True): 5,  # T2, one word
}
NOTORIETY_RATIO = 3  # a non-eligible T1 namesake with >= 3x sitelinks makes the row ambiguous
YEAR_TOLERANCE = 1  # years of difference tolerated between seed hint and Wikidata
MAX_STORED_INELIGIBLE = 3  # every eligible candidate is stored; ineligible ones are capped
MAX_NOTABLE_WORKS = 5  # P800 values kept per confirmed author
ENRICH_PER_AMBIGUOUS = 3  # best eligible candidates of an ambiguous row enriched (confirmed=0)
PIPELINE_VERSION = "0.1.0"
OVERRIDES_PATH = ROOT / "data" / "input" / "overrides.csv"

# Claim extraction
SCHEMA_PATH = ROOT / "sql" / "schema.sql"
DB_PATH = ROOT / "data" / "output" / "authors.db"
OUTPUT_DIR = ROOT / "data" / "output"
GENDERS = {"Q6581097": "male", "Q6581072": "female"}  # others: label from Wikidata
CALENDARS = {"Q1985727": "gregorian", "Q1985786": "julian"}
ENTITY_TYPES = {HUMAN: "human", **{q: n.replace(" ", "_") for q, n in PSEUDONYM_TYPES.items()}}
SITE_URLS = {"eswiki": "https://es.wikipedia.org/wiki/", "enwiki": "https://en.wikipedia.org/wiki/"}

# Quality report
GOLD_PATH = ROOT / "data" / "input" / "gold_sample.csv"
REPORT_PATH = OUTPUT_DIR / "quality_report.md"
METRICS_PATH = OUTPUT_DIR / "metrics.json"
THRESHOLDS = {
    "wikidata_coverage_min": 0.90,
    "ambiguous_max": 0.05,
    "not_found_max": 0.03,
    "precision_min": 0.95,
    "secondary_sources_max": 0.02,
}
MAX_LIFESPAN_YEARS = 110

# Spanish given names (as written in the seed) -> original/English forms, used only when the
# query as written yields no eligible candidate. Keys are name keys (no accents). The list is
# small and comes from the seed itself (e.g. "Carlos Dickens", "Guillermo Shakespeare"); it is
# biased towards that data and does not cover surnames or transliterations.
GIVEN_NAME_EXONYMS = {
    "carlos": ("Charles",),
    "guillermo": ("William",),
    "julio": ("Jules",),
    "leon": ("Leo", "Lev"),
    "maximo": ("Maxim",),
    "anton": ("Anton",),
    "juan jacobo": ("Jean-Jacques",),
    "raimundo": ("Ramon",),
    "jorge": ("George",),
    "alejandro": ("Alexander",),
    "enrique": ("Henry",),
    "eduardo": ("Edward",),
    "ricardo": ("Richard",),
    "tomas": ("Thomas",),
}
