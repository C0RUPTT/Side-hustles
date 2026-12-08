"""Small HTTP helper: polite rate limiting and retries with backoff."""

from __future__ import annotations

import time
from typing import Any

import requests

USER_AGENT = "skinbot/0.1"


class HttpError(Exception):
    def __init__(self, status: int, body: str):
        super().__init__(f"HTTP {status}: {body[:200]}")
        self.status = status


class Http:
    def __init__(self, min_interval: float = 0.0, headers: dict[str, str] | None = None,
                 session: requests.Session | None = None, timeout: float = 20.0, retries: int = 3):
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT, **(headers or {})})
        self.min_interval = min_interval
        self.timeout = timeout
        self.retries = retries
        self._last = 0.0

    def _wait(self) -> None:
        gap = time.monotonic() - self._last
        if gap < self.min_interval:
            time.sleep(self.min_interval - gap)
        self._last = time.monotonic()

    def request(self, method: str, url: str, **kw: Any) -> Any:
        delay = 2.0
        for attempt in range(self.retries + 1):
            self._wait()
            try:
                r = self.session.request(method, url, timeout=self.timeout, **kw)
            except requests.RequestException:
                if attempt == self.retries:
                    raise
                time.sleep(delay)
                delay *= 2
                continue
            if r.status_code == 429 or r.status_code >= 500:
                if attempt == self.retries:
                    raise HttpError(r.status_code, r.text)
                retry_after = r.headers.get("Retry-After")
                time.sleep(float(retry_after) if retry_after and retry_after.isdigit() else delay)
                delay *= 2
                continue
            if r.status_code >= 400:
                raise HttpError(r.status_code, r.text)
            return r.json() if r.content else None
        raise RuntimeError("unreachable")

    def get(self, url: str, **kw: Any) -> Any:
        return self.request("GET", url, **kw)

    def post(self, url: str, **kw: Any) -> Any:
        return self.request("POST", url, **kw)
