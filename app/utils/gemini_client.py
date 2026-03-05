"""
Shared Gemini Client with Rate Limiting & Retry
=================================================
Optimised for Gemini FREE-TIER quota:
  - gemini-2.0-flash free limits ≈ 15 RPM / 1 500 RPD / 1 M TPM
  1. Enforcing a generous minimum gap between requests (rate limiting)
  2. Aggressive retries with exponential backoff + jitter on 429/503
  3. Daily request counter to avoid hitting RPD cap
  4. Using a single shared client instance
"""

import asyncio
import random
import re
import time
import logging
from datetime import date
import google.generativeai as genai

from app.config import GEMINI_API_KEY, GEMINI_MODEL

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────
#  FREE-TIER SAFE RATE LIMITER
# ──────────────────────────────────────────────────────
_MIN_INTERVAL = 8.0         # ~7.5 RPM → well under 15 RPM free-tier cap
_MAX_RETRIES = 6            # retry up to 6 times on transient errors
_INITIAL_BACKOFF = 30.0     # first retry waits 30 s
_BACKOFF_MULTIPLIER = 2.0   # each subsequent retry doubles
_MAX_BACKOFF = 300.0        # cap single wait at 5 min
_JITTER_RANGE = 0.25        # ±25 % jitter on backoff
_DAILY_REQUEST_LIMIT = 1400 # stay below 1 500 RPD with headroom

_last_call_time: float = 0.0
_lock = asyncio.Lock()
_configured = False

# Simple per-day request counter
_daily_count: int = 0
_daily_date: str = ""


def _ensure_configured():
    """Configure genai exactly once."""
    global _configured
    if not _configured and GEMINI_API_KEY:
        genai.configure(api_key=GEMINI_API_KEY)
        _configured = True


def _check_daily_limit():
    """Reset counter on new day; raise if daily cap exceeded."""
    global _daily_count, _daily_date
    today = date.today().isoformat()
    if _daily_date != today:
        _daily_date = today
        _daily_count = 0
    if _daily_count >= _DAILY_REQUEST_LIMIT:
        raise RuntimeError(
            f"Daily Gemini free-tier request limit reached ({_DAILY_REQUEST_LIMIT}). "
            "Wait until tomorrow or upgrade your API plan."
        )


def _is_quota_exhausted(error_str: str) -> bool:
    """Return True when the error indicates PERMANENT quota exhaustion (not temporary rate limit)."""
    low = error_str.lower()
    # "exceeded your current quota" / "check your plan and billing" → quota is gone
    return ("exceeded your current quota" in low
            or "check your plan and billing" in low
            or "billing" in low)


def _is_retryable(error_str: str) -> bool:
    """Return True for transient / rate-limit errors worth retrying."""
    # If the quota is permanently exhausted, retrying won't help
    if _is_quota_exhausted(error_str):
        return False
    markers = ("429", "ResourceExhausted", "503", "overloaded",
               "rate limit", "RESOURCE_EXHAUSTED",
               "too many requests", "internal error")
    low = error_str.lower()
    return any(m.lower() in low for m in markers)


def _parse_retry_delay(error_str: str) -> float | None:
    """Try to extract a server-suggested retry delay (seconds)."""
    # "Retry after 42s", "retry in 42.5 seconds", etc.
    m = re.search(r'retry\s*(?:after|in)\s*(\d+\.?\d*)\s*s', error_str, re.I)
    if m:
        return float(m.group(1))
    # plain number of seconds
    m = re.search(r'(\d+\.?\d*)\s*second', error_str, re.I)
    if m:
        return float(m.group(1))
    return None


async def gemini_generate(prompt: str, model_name: str = None) -> str:
    """
    Call Gemini with rate limiting and automatic retry on transient errors.

    Designed for FREE-TIER usage:
      • Caps request rate at ~7 RPM
      • Retries up to 6 times with exponential backoff + jitter
      • Tracks daily request count to avoid 1 500 RPD limit

    Args:
        prompt: The prompt to send
        model_name: Optional model override (defaults to config)

    Returns:
        The response text

    Raises:
        Exception: If all retries are exhausted or a non-retryable error occurs
    """
    global _last_call_time, _daily_count

    if not GEMINI_API_KEY:
        raise ValueError("No Gemini API key configured")

    _ensure_configured()
    _check_daily_limit()

    model = genai.GenerativeModel(model_name or GEMINI_MODEL)

    backoff = _INITIAL_BACKOFF

    for attempt in range(_MAX_RETRIES + 1):
        # ── rate limit: enforce minimum gap between calls ──
        async with _lock:
            now = time.monotonic()
            elapsed = now - _last_call_time
            if elapsed < _MIN_INTERVAL:
                wait = _MIN_INTERVAL - elapsed
                logger.debug(f"Rate limiting: waiting {wait:.1f}s before Gemini call")
                await asyncio.sleep(wait)
            _last_call_time = time.monotonic()

        # ── make the call ──
        try:
            response = await asyncio.to_thread(model.generate_content, prompt)
            _daily_count += 1
            logger.debug(f"Gemini call OK (daily count: {_daily_count}/{_DAILY_REQUEST_LIMIT})")
            return response.text.strip()

        except Exception as e:
            error_str = str(e)

            # ── quota permanently exhausted → fail immediately so fallback kicks in ──
            if _is_quota_exhausted(error_str):
                logger.warning(
                    f"Gemini FREE-TIER quota exhausted — failing immediately "
                    f"so the next provider can take over. ({error_str[:120]})"
                )
                raise

            if _is_retryable(error_str) and attempt < _MAX_RETRIES:
                # Use server-suggested delay if available, else exponential backoff
                server_delay = _parse_retry_delay(error_str)
                retry_delay = max(server_delay or 0, backoff)
                # Add jitter to avoid thundering herd
                jitter = retry_delay * _JITTER_RANGE * (2 * random.random() - 1)
                retry_delay = min(retry_delay + jitter, _MAX_BACKOFF)

                logger.warning(
                    f"Gemini transient error (attempt {attempt + 1}/{_MAX_RETRIES + 1}): "
                    f"{error_str[:120]}… — retrying in {retry_delay:.0f}s"
                )
                await asyncio.sleep(retry_delay)
                backoff = min(backoff * _BACKOFF_MULTIPLIER, _MAX_BACKOFF)
                continue

            # Non-retryable error or retries exhausted
            if attempt >= _MAX_RETRIES:
                logger.error(
                    f"Gemini call failed after {_MAX_RETRIES + 1} attempts: {error_str[:200]}"
                )
            raise
