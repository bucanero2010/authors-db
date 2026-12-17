import io
import json

import pytest
import requests
import requests_cache
import urllib3
from requests.adapters import BaseAdapter

from authors_db.http import HttpClient, HttpError, OfflineCacheMiss, parse_retry_after


class ScriptedAdapter(BaseAdapter):
    """Returns canned responses in order and records every request."""

    def __init__(self, script):
        super().__init__()
        self.script = list(script)
        self.calls = []

    def send(self, request, **kwargs):
        self.calls.append(request)
        status, headers, body = self.script.pop(0)
        raw = urllib3.HTTPResponse(
            body=io.BytesIO(json.dumps(body).encode()),
            headers={"Content-Type": "application/json", **headers},
            status=status,
            preload_content=False,
            request_url=request.url,
        )
        return self.build_response(request, raw)

    def build_response(self, request, raw):
        return requests.adapters.HTTPAdapter().build_response(request, raw)

    def close(self):
        pass


def make_client(tmp_path, script, **kwargs):
    session = requests_cache.CachedSession(
        str(tmp_path / "cache"),
        backend="sqlite",
        expire_after=requests_cache.NEVER_EXPIRE,
        filter_fn=lambda r: '"maxlag"' not in r.text,
    )
    adapter = ScriptedAdapter(script)
    session.mount("https://", adapter)
    sleeps = []
    clock = {"t": 0.0}

    def sleep(seconds):
        sleeps.append(seconds)
        clock["t"] += seconds

    client = HttpClient(session=session, sleep=sleep, clock=lambda: clock["t"], **kwargs)
    return client, adapter, sleeps


URL = "https://www.wikidata.org/w/api.php"


def test_user_agent_is_generic(tmp_path):
    client, adapter, _ = make_client(tmp_path, [(200, {}, {"ok": 1})])
    client.get_json(URL, {"a": 1})
    agent = adapter.calls[0].headers["User-Agent"]
    assert agent.startswith("authors-db/")
    assert "@" not in agent


def test_second_call_is_served_from_cache(tmp_path):
    client, adapter, _ = make_client(tmp_path, [(200, {}, {"ok": 1})])
    assert client.get_json(URL, {"a": 1}) == {"ok": 1}
    assert client.get_json(URL, {"a": 1}) == {"ok": 1}
    assert len(adapter.calls) == 1
    assert client.stats["www.wikidata.org"] == {"requests": 1, "cached": 1}


def test_rate_limit_spaces_real_requests(tmp_path):
    client, _, sleeps = make_client(tmp_path, [(200, {}, {"n": 1}), (200, {}, {"n": 2})])
    client.get_json(URL, {"a": 1})
    client.get_json(URL, {"a": 2})
    assert sleeps and sleeps[0] == pytest.approx(1.0)


def test_retry_after_is_respected(tmp_path):
    client, adapter, sleeps = make_client(
        tmp_path, [(429, {"Retry-After": "30"}, {}), (200, {}, {"ok": 1})]
    )
    assert client.get_json(URL) == {"ok": 1}
    assert 30 in sleeps
    assert len(adapter.calls) == 2


def test_exponential_backoff_without_retry_after(tmp_path):
    script = [(503, {}, {}), (503, {}, {}), (200, {}, {"ok": 1})]
    client, _, sleeps = make_client(tmp_path, script, backoff_base=2.0)
    client.get_json(URL)
    assert 2.0 in sleeps and 4.0 in sleeps


def test_maxlag_is_retried_and_not_cached(tmp_path):
    lag = {"error": {"code": "maxlag", "info": "lagged"}}
    client, adapter, sleeps = make_client(
        tmp_path, [(200, {"Retry-After": "5"}, lag), (200, {}, {"ok": 1})]
    )
    assert client.get_json(URL, {"maxlag": 5}) == {"ok": 1}
    assert 5 in sleeps
    assert len(adapter.calls) == 2


def test_retries_exhausted(tmp_path):
    client, _, _ = make_client(tmp_path, [(429, {}, {})] * 3, max_retries=2)
    with pytest.raises(HttpError):
        client.get_json(URL)


def test_non_retryable_status_fails_fast(tmp_path):
    client, adapter, _ = make_client(tmp_path, [(403, {}, {})])
    with pytest.raises(HttpError):
        client.get_json(URL)
    assert len(adapter.calls) == 1


def test_offline_fails_without_cache_and_makes_no_request(tmp_path):
    client, adapter, _ = make_client(tmp_path, [], offline=True)
    with pytest.raises(OfflineCacheMiss):
        client.get_json(URL, {"a": 1})
    assert adapter.calls == []


def test_offline_uses_cache(tmp_path):
    online, _, _ = make_client(tmp_path, [(200, {}, {"ok": 1})])
    online.get_json(URL, {"a": 1})
    offline, adapter, _ = make_client(tmp_path, [], offline=True)
    assert offline.get_json(URL, {"a": 1}) == {"ok": 1}
    assert adapter.calls == []


def test_parse_retry_after():
    assert parse_retry_after("30") == 30.0
    assert parse_retry_after(None) is None
    assert parse_retry_after("garbage") is None
    assert parse_retry_after("Thu, 01 Jan 1970 00:01:00 GMT", now=0) == 60.0
