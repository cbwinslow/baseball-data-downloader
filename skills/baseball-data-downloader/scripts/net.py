"""Shared retry-on-transient-failure helper for every download script in this
skill. None of the four sources (Statcast/Savant, MLB Stats API, Retrosheet,
Lahman/GitHub) publish an official rate limit, but real production use
against these exact sources has hit real transient failures under sustained
load -- confirmed directly, not hypothetical:

- MLB Stats API: real 503s ("first byte timeout") on 5 of 126 historical
  season pulls during a real full-history bootstrap (cbwinslow/mlb-baseball).
- Retrosheet: a real bootstrap hit ConnectionError ("Remote end closed
  connection without response") after sustained repeated requests.

Mirrors cbwinslow/mlb-baseball's own mlb_baseball/net.py pattern (same
project, same sources, already proven in production) rather than inventing
a new one.
"""

import time

import requests

DEFAULT_MAX_ATTEMPTS = 4
DEFAULT_BACKOFF_SECONDS = 5.0
RETRYABLE_STATUS_CODES = {408, 425, 429}


def _is_retryable_status(status_code: int | None) -> bool:
    return status_code in RETRYABLE_STATUS_CODES or (status_code is not None and status_code >= 500)


def _retry_delay(response, attempt: int, backoff_seconds: float) -> float:
    """Honor a server's numeric Retry-After response when it is bounded."""
    headers = getattr(response, "headers", {}) or {}
    retry_after = headers.get("Retry-After")
    try:
        if retry_after is not None:
            return min(float(retry_after), 300.0)
    except (TypeError, ValueError):
        pass
    return backoff_seconds * attempt


def get_with_retry(
    url: str,
    *,
    timeout: int = 60,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    backoff_seconds: float = DEFAULT_BACKOFF_SECONDS,
    stream: bool = False,
) -> requests.Response:
    for attempt in range(1, max_attempts + 1):
        try:
            response = requests.get(url, timeout=timeout, stream=stream)
        except requests.exceptions.RequestException as exc:
            if attempt == max_attempts:
                raise
            wait = backoff_seconds * attempt
            print(f"net: {url} failed ({exc}); retrying in {wait:.0f}s ({attempt}/{max_attempts})")
            time.sleep(wait)
            continue
        status_code = response.status_code
        if not _is_retryable_status(status_code) or attempt == max_attempts:
            return response
        wait = _retry_delay(response, attempt, backoff_seconds)
        print(f"net: {url} returned {status_code}; retrying in {wait:.0f}s ({attempt}/{max_attempts})")
        time.sleep(wait)
    raise AssertionError("unreachable")


def call_with_retry(
    fn,
    *args,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    backoff_seconds: float = DEFAULT_BACKOFF_SECONDS,
    **kwargs,
):
    """Like get_with_retry, but for library calls that make their own internal
    HTTP requests (pybaseball, statsapi) rather than a URL fetched directly.
    Non-retryable 4xx responses are never retried regardless of max_attempts
    -- a 404 fails identically every time, so retrying it just burns the
    full backoff budget for a result that can never change."""
    for attempt in range(1, max_attempts + 1):
        try:
            return fn(*args, **kwargs)
        except requests.exceptions.RequestException as exc:
            response = exc.response if isinstance(exc, requests.exceptions.HTTPError) else None
            status_code = getattr(response, "status_code", None)
            if (status_code is not None and not _is_retryable_status(status_code)) or attempt == max_attempts:
                raise
            wait = _retry_delay(response, attempt, backoff_seconds)
            print(f"net: {fn.__name__} failed ({exc}); retrying in {wait:.0f}s ({attempt}/{max_attempts})")
            time.sleep(wait)
    raise AssertionError("unreachable")
