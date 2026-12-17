"""Record Wikidata API responses for the offline test fixtures.

Usage: .venv/Scripts/python.exe scripts/record_fixtures.py
Responses are stored under a canonical key so tests can replay them without network.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from authors_db import config  # noqa: E402
from authors_db.candidates.wikidata import WikidataGenerator, _slim  # noqa: E402
from authors_db.http import HttpClient  # noqa: E402

CASES = [
    "Ellis Bell",
    "J. D. Robb",
    "Фёдор Достоевский",
    "Fiódor Dostoievski",
    "Dostoyevsky",
    "Lucila Godoy Alcayaga",
    "Encarnación Aragoneses",
    "Ellery Queen",
    "Mary Wollstonecraft Godwin",
    "Tom Wolfe",
    "Thomas Wolfe",
    "Thomas Mann",
    "Ma Jian",
    "Michael Jackson",
    "John Gardner",
    "Shelley",
    "Tomás Ibarrola Sáenz",
    "Lucía Benavente Ortuño",
    "Alexandre Dumas",
    "Alexandre Dumas fils",
    "Camilo José Cela",
    "Cela Conde",
    "Gabriel García Márquez",
    "Henry James",
    "Álvaro de Campos",
    "Carmen Mola",
    "Juan Manuel",
    "Rosalía",
    "Dante",
    "Brontë",
    "Guillén",
    "Goytisolo",
    "Machado",
    "Santa Teresa",
    "John Williams",
    "Sapphire",
    "Fígaro",
    "Voltaire",
    "Stendhal",
    "Molière",
    "Carlos Dickens",
    "Charles Dickens",
    "Guillermo Shakespeare",
    "William Shakespeare",
    "Carlos Fuentes",
    "H. Bustos Domecq",
    "Cide Hamete Benengeli",
    "Henry James Sr.",
    "Gabo",
    "Clarín",
    "Petrarca",
    "Eurípides",
    "Safo",
    "Heródoto",
    "Juan Ruiz",
    "Thomas Ibarrola Sáenz",  # given-name variant of an invented author
]


def shrink(entity: dict) -> dict:
    """Keep only what the code under test reads (sitelink count and es/en titles)."""
    slim = _slim(entity)
    slim["sitelinks"] = {
        site: ({"site": site, "title": link["title"]} if site in ("eswiki", "enwiki") else {})
        for site, link in slim.get("sitelinks", {}).items()
    }
    return slim


def call_key(params: dict) -> str:
    return json.dumps({k: v for k, v in params.items() if k != "maxlag"}, sort_keys=True)


class Recorder:
    def __init__(self, http: HttpClient, store: dict) -> None:
        self.http, self.store = http, store

    def get_json(self, url, params=None):
        data = self.http.get_json(url, params)
        if params and params.get("action") == "wbgetentities":
            data = {
                **data,
                "entities": {
                    k: (shrink(v) if "missing" not in v else v) for k, v in data["entities"].items()
                },
            }
        self.store[call_key(params or {})] = data
        return data


def main() -> None:
    store: dict = {}
    generator = WikidataGenerator(Recorder(HttpClient(), store))
    for name in CASES:
        found = generator.candidates(name)
        print(name, "->", [(c.external_id, c.match_type, c.eligible) for c in found][:4])
    out = ROOT / "tests" / "fixtures" / "wikidata_calls.json"
    out.write_text(
        json.dumps(store, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
        encoding="utf-8",
    )
    print(len(store), "calls,", out.stat().st_size // 1024, "KiB; api:", config.WIKIDATA_API)


if __name__ == "__main__":
    main()
