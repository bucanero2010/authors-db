"""Cached, rate-limited HTTP client with an offline mode."""

from __future__ import annotations

import email.utils
import time
from collections import defaultdict
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests
import requests_cache

from authors_db import config


class OfflineCacheMiss(RuntimeError):
    """Raised in offline mode when a request is not in the cache."""


class HttpError(RuntimeError):
    """Raised when a request fails for good (non-retryable status or retries exhausted)."""


def _is_maxlag(text: str) -> bool:
    return '"code":"maxlag"' in text.replace(" ", "")[:400]


def parse_retry_after(value: str | None, now: float | None = None) -> float | None:
    """Parse a Retry-After header (seconds or HTTP date) into seconds."""
    if not value:
        return None
    value = value.strip()
    if value.isdigit():
        return float(value)
    try:
        when = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    current = time.time() if now is None else now
    return max(0.0, when.timestamp() - current)


class HttpClient:
    def __init__(
        self,
        *,
        offline: bool = False,
        cache_name: str | Path = config.CACHE_NAME,
        user_agent: str = config.USER_AGENT,
        min_interval: float = config.MIN_REQUEST_INTERVAL,
        max_retries: int = config.MAX_RETRIES,
        backoff_base: float = config.BACKOFF_BASE,
        session: requests.Session | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.offline = offline
        self.min_interval = min_interval
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self._sleep = sleep
        self._clock = clock
        self._last_request: float | None = None
        # UTC timestamp (ISO, seconds) at which the last returned payload was fetched from
        # the network. For cached responses it is the original fetch time, so it is stable.
        self.last_fetched_at: str | None = None
        self.stats: dict[str, dict[str, int]] = defaultdict(lambda: {"requests": 0, "cached": 0})
        if session is None:
            Path(cache_name).parent.mkdir(parents=True, exist_ok=True)
            session = requests_cache.CachedSession(
                str(cache_name),
                backend="sqlite",
                expire_after=requests_cache.NEVER_EXPIRE,
                allowable_codes=(200,),
                filter_fn=lambda response: not _is_maxlag(response.text),
            )
        self.session = session
        self.session.headers["User-Agent"] = user_agent

    def _throttle(self) -> None:
        if self._last_request is None:
            return
        wait = self.min_interval - (self._clock() - self._last_request)
        if wait > 0:
            self._sleep(wait)

    def _wait(self, seconds: float) -> None:
        self._sleep(min(seconds, config.MAX_WAIT))

    def _stamp(self, response: requests.Response) -> None:
        created = getattr(response, "created_at", None) or datetime.now(UTC)
        self.last_fetched_at = created.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    def _lookup(self, url: str, params: dict[str, Any] | None) -> Any:
        """Cached response for this request, or None. Never touches the network."""
        prepared = self.session.prepare_request(requests.Request("GET", url, params=params))
        return self.session.cache.get_response(self.session.cache.create_key(prepared))

    def get_json(self, url: str, params: dict[str, Any] | None = None) -> Any:
        host = urlparse(url).netloc
        cached = self._lookup(url, params)
        if cached is not None and cached.status_code == 200:
            self.stats[host]["cached"] += 1
            self._stamp(cached)
            return cached.json()
        if self.offline:
            raise OfflineCacheMiss(f"offline mode and not cached: {url} {params}")

        last_status = None
        for attempt in range(self.max_retries + 1):
            self._throttle()
            response = self.session.get(url, params=params, timeout=60)
            self._last_request = self._clock()
            if getattr(response, "from_cache", False):
                self.stats[host]["cached"] += 1
                self._stamp(response)
                return response.json()
            self.stats[host]["requests"] += 1
            last_status = response.status_code
            retry_after = parse_retry_after(response.headers.get("Retry-After"))
            if response.status_code == 200 and not _is_maxlag(response.text):
                self._stamp(response)
                return response.json()
            if response.status_code == 200 or response.status_code in (429, 500, 502, 503, 504):
                delay = retry_after if retry_after is not None else self.backoff_base * 2**attempt
                self._wait(delay)
                continue
            raise HttpError(f"HTTP {response.status_code} for {url}")
        raise HttpError(f"retries exhausted (last status {last_status}) for {url}")
