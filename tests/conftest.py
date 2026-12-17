import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


class FixtureHttp:
    """Replays recorded Wikidata API responses; any unrecorded call fails the test."""

    def __init__(self) -> None:
        raw = json.loads((FIXTURES / "wikidata_calls.json").read_text(encoding="utf-8"))
        self.calls = raw
        self.requested: list[str] = []

    def get_json(self, url, params=None):
        key = json.dumps({k: v for k, v in (params or {}).items() if k != "maxlag"}, sort_keys=True)
        self.requested.append(key)
        if key not in self.calls:
            raise AssertionError(f"call not recorded in fixtures: {key}")
        return self.calls[key]


@pytest.fixture(scope="session")
def fixture_http():
    return FixtureHttp()


@pytest.fixture(scope="session")
def wikidata(fixture_http):
    from authors_db.candidates.wikidata import WikidataGenerator

    return WikidataGenerator(fixture_http)
