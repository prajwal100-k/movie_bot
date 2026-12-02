"""Resolve and cache movie posters from Wikipedia page images.

The dataset only stores Wikipedia article URLs, so posters are resolved lazily
from each article's page image and cached on disk. Missing images are cached as
negative markers so repeated lookups do not hit the network.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import BinaryIO, Protocol

from movie_bot.config import (
    POSTER_CACHE_DIR,
    POSTER_MAX_BYTES,
    POSTER_THUMB_SIZE,
    POSTER_TIMEOUT_SECONDS,
    POSTER_USER_AGENT,
)

_ALLOWED_PAGE_HOSTS = {"en.wikipedia.org", "www.en.wikipedia.org"}
_ALLOWED_IMAGE_HOSTS = {"upload.wikimedia.org"}
_IMAGE_SUFFIXES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}
_MISSING_SUFFIX = ".missing"
_CHUNK_SIZE = 64 * 1024
_MAX_CONCURRENCY = 1
_API_MIN_INTERVAL = 1.0
_API_COOLDOWN = 5.0


class PosterUnavailableError(OSError):
    """A transient poster lookup failure that should not be cached as missing."""


class PosterSource(Protocol):
    """Finds and downloads a poster image for a Wikipedia article title."""

    def find(self, title: str) -> str | None: ...

    def download(self, url: str) -> tuple[bytes, str]: ...


def parse_wiki_title(wiki_page: str) -> str:
    """Return the article title from an English Wikipedia URL."""
    parts = urllib.parse.urlsplit(wiki_page)
    if parts.scheme != "https" or parts.hostname not in _ALLOWED_PAGE_HOSTS:
        raise ValueError("Poster source must be an English Wikipedia URL")

    if parts.path.startswith("/wiki/"):
        title = urllib.parse.unquote(parts.path[len("/wiki/") :])
    elif parts.path == "/w/index.php":
        title = urllib.parse.parse_qs(parts.query).get("title", [""])[0]
    else:
        raise ValueError("Unsupported Wikipedia URL")

    title = title.replace("_", " ").strip()
    if not title:
        raise ValueError("Wikipedia URL has no article title")
    return title


def _request(url: str, timeout: float) -> BinaryIO:
    request = urllib.request.Request(url, headers={"User-Agent": POSTER_USER_AGENT})
    return urllib.request.urlopen(request, timeout=timeout)


def _retry_after(error: urllib.error.HTTPError) -> float:
    raw = error.headers.get("Retry-After") if error.headers else None
    try:
        seconds = float(raw)
    except (TypeError, ValueError):
        seconds = _API_COOLDOWN
    return min(max(seconds, _API_MIN_INTERVAL), _API_COOLDOWN)


class WikipediaPosterSource:
    """MediaWiki page-image adapter with host, type, and size validation."""

    def __init__(
        self,
        thumb_size: int = POSTER_THUMB_SIZE,
        timeout: float = POSTER_TIMEOUT_SECONDS,
        max_bytes: int = POSTER_MAX_BYTES,
        open_url: Callable[[str, float], BinaryIO] = _request,
    ) -> None:
        self.thumb_size = thumb_size
        self.timeout = timeout
        self.max_bytes = max_bytes
        self._open_url = open_url
        self._slots = threading.BoundedSemaphore(_MAX_CONCURRENCY)
        self._last_api_at = 0.0
        self._blocked_until = 0.0

    def find(self, title: str) -> str | None:
        params = urllib.parse.urlencode(
            {
                "action": "query",
                "format": "json",
                "formatversion": "2",
                "prop": "pageimages",
                "piprop": "thumbnail",
                "pithumbsize": self.thumb_size,
                "pilicense": "any",
                "redirects": "1",
                "titles": title,
            }
        )
        url = f"https://en.wikipedia.org/w/api.php?{params}"
        with self._slots:
            payload = self._fetch_page_image(url)

        pages = payload.get("query", {}).get("pages", [])
        if not pages:
            return None
        thumbnail = pages[0].get("thumbnail") or {}
        source = thumbnail.get("source")
        return source if isinstance(source, str) else None

    def _fetch_page_image(self, url: str) -> dict[str, object]:
        self._wait_for_api_slot()
        try:
            with self._open_url(url, self.timeout) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code != 429:
                raise
            self._blocked_until = max(
                self._blocked_until,
                time.monotonic() + _retry_after(error),
            )
            raise PosterUnavailableError("Wikipedia rate limited the request") from error

    def _wait_for_api_slot(self) -> None:
        now = time.monotonic()
        wait = max(
            self._blocked_until - now,
            _API_MIN_INTERVAL - (now - self._last_api_at),
        )
        if wait > 0:
            time.sleep(wait)
        self._last_api_at = time.monotonic()

    def download(self, url: str) -> tuple[bytes, str]:
        parts = urllib.parse.urlsplit(url)
        if parts.scheme != "https" or parts.hostname not in _ALLOWED_IMAGE_HOSTS:
            raise ValueError("Poster image must come from Wikimedia uploads")

        with self._slots, self._open_url(url, self.timeout) as response:
            content_type = response.headers.get_content_type()
            chunks: list[bytes] = []
            total = 0
            while chunk := response.read(_CHUNK_SIZE):
                total += len(chunk)
                if total > self.max_bytes:
                    raise ValueError("Poster image is too large")
                chunks.append(chunk)
        return b"".join(chunks), content_type


class PosterService:
    """Cache-first poster resolver keyed by Wikipedia article title."""

    def __init__(
        self,
        source: PosterSource | None = None,
        cache_dir: Path = POSTER_CACHE_DIR,
        enabled: bool = True,
    ) -> None:
        self.source = source or WikipediaPosterSource()
        self.cache_dir = cache_dir
        self.enabled = enabled
        self._locks: dict[str, threading.Lock] = {}
        self._locks_guard = threading.Lock()

    def get(self, wiki_page: str) -> Path | None:
        """Return a cached image path, fetching it on first use."""
        if not self.enabled:
            return None

        title = parse_wiki_title(wiki_page)
        key = hashlib.sha256(title.encode("utf-8")).hexdigest()
        with self._lock_for(key):
            cached = self._cached(key)
            if cached is not None:
                return cached
            if (self.cache_dir / f"{key}{_MISSING_SUFFIX}").exists():
                return None

            try:
                image_url = self.source.find(title)
            except (OSError, ValueError):
                return None
            if not image_url:
                self._mark_missing(key)
                return None

            try:
                data, content_type = self.source.download(image_url)
            except OSError:
                return None
            except ValueError:
                self._mark_missing(key)
                return None

            suffix = _IMAGE_SUFFIXES.get(content_type)
            if suffix is None or not data:
                self._mark_missing(key)
                return None
            return self._write(key, suffix, data)

    def _lock_for(self, key: str) -> threading.Lock:
        with self._locks_guard:
            return self._locks.setdefault(key, threading.Lock())

    def _cached(self, key: str) -> Path | None:
        for path in self.cache_dir.glob(f"{key}.*"):
            if path.suffix in _IMAGE_SUFFIXES.values() and path.stat().st_size > 0:
                return path
        return None

    def _mark_missing(self, key: str) -> None:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        (self.cache_dir / f"{key}{_MISSING_SUFFIX}").touch()

    def _write(self, key: str, suffix: str, data: bytes) -> Path:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        path = self.cache_dir / f"{key}{suffix}"
        fd, temp_name = tempfile.mkstemp(dir=self.cache_dir, suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            os.replace(temp_name, path)
        except BaseException:
            Path(temp_name).unlink(missing_ok=True)
            raise
        return path
