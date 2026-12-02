"""Extract structured filters from natural-language queries.

NLU-lite: regex rules turn phrases like "horror movies from the 90s
starring Tom Hanks" into metadata filters (genre, years, origin, people)
plus the remaining free-text keywords used for TF-IDF ranking.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from movie_bot.config import GENRE_KEYWORDS, GENRE_VARIANTS, ORIGIN_ALIASES

_YEAR = r"(?:19|20)\d{2}"

_DECADE_4_RE = re.compile(rf"\b(?:the\s+)?({_YEAR}0)s\b", re.IGNORECASE)
_DECADE_2_RE = re.compile(r"\b(?:the\s+)?(\d\d)s\b", re.IGNORECASE)
_BETWEEN_RE = re.compile(rf"\bbetween\s+({_YEAR})\s+(?:and|-|to)\s+({_YEAR})\b", re.IGNORECASE)
_AFTER_RE = re.compile(rf"\b(?:after|newer than|later than)\s+({_YEAR})\b", re.IGNORECASE)
_SINCE_RE = re.compile(rf"\bsince\s+({_YEAR})\b", re.IGNORECASE)
_FROM_RE = re.compile(rf"\b(?:from|in|during|released in|made in)\s+({_YEAR})\b", re.IGNORECASE)
_BEFORE_RE = re.compile(rf"\b(?:before|older than|prior to)\s+({_YEAR})\b", re.IGNORECASE)
_UNTIL_RE = re.compile(rf"\b(?:until|till|through)\s+({_YEAR})\b", re.IGNORECASE)
_BARE_YEAR_RE = re.compile(rf"\b({_YEAR})\b", re.IGNORECASE)

# Capitalized name chunks: "Tom Hanks", "Robert De Niro", "Tom Hanks and Meg Ryan".
_NAME_CHUNK = r"[A-Z][\w'’\-]*(?:\s+[A-Z][\w'’\-]*){0,3}"
_STARRING_RE = re.compile(
    r"\b(?:starring|featuring|with)\s+"
    rf"({_NAME_CHUNK}(?:\s*(?:,|and|&)\s*{_NAME_CHUNK})*)"
)
_DIRECTED_RE = re.compile(rf"\b(?:directed by|directors?)\s+({_NAME_CHUNK})")

_CONNECTORS = r"(?:and|or|the|a|an|of|in|from|by|with|about|for|that|which|to|on)"

_TOKEN_RE = re.compile(r"[a-z0-9']+")

# Intent words that carry no retrieval value once filters are extracted.
_NOISE_WORDS = {
    "movie",
    "movies",
    "film",
    "films",
    "plot",
    "plots",
    "please",
    "show",
    "find",
    "search",
    "list",
    "watch",
    "recommend",
    "recommendation",
    "recommendations",
    "suggest",
}


@dataclass
class ParsedQuery:
    """Metadata filters + free-text keywords extracted from a user message."""

    free_text: str = ""
    year_min: int | None = None
    year_max: int | None = None
    year_exact: int | None = None
    genres: list[str] = field(default_factory=list)
    origin: str | None = None
    people: list[str] = field(default_factory=list)

    def summary(self) -> str:
        parts = []
        if self.year_exact is not None:
            parts.append(f"year: {self.year_exact}")
        else:
            if self.year_min is not None:
                parts.append(f"from: {self.year_min}")
            if self.year_max is not None:
                parts.append(f"until: {self.year_max}")
        if self.genres:
            parts.append("genre: " + ", ".join(self.genres))
        if self.origin:
            parts.append(f"origin: {self.origin}")
        if self.people:
            parts.append("people: " + ", ".join(self.people))
        if self.free_text:
            parts.append(f'text: "{self.free_text}"')
        return " | ".join(parts) if parts else "no filters"


def keyword_pattern(term: str) -> str:
    """Regex for a term whose spaces/hyphens match either variant.

    "sci-fi" -> ``sci[\\s\\-]+fi`` so it matches "sci-fi" and "sci fi".
    """
    chunks = re.split(r"[\s\-]+", term)
    return r"[\s\-]+".join(re.escape(chunk) for chunk in chunks)


def genre_match_regex(genre: str) -> str:
    """Regex matching a genre keyword across its dataset spellings."""
    variants = GENRE_VARIANTS.get(genre, (genre,))
    alternatives = "|".join(keyword_pattern(v) for v in variants)
    return f"(?:{alternatives})"


def _split_names(chunk: str) -> list[str]:
    names = [n.strip(" .,") for n in re.split(r"\s*(?:,|and|&)\s+", chunk)]
    return [n for n in names if n]


def _overlaps_any(spans: list[tuple[int, int]], span: tuple[int, int]) -> bool:
    start, end = span
    return any(start < b and end > a for a, b in spans)


def _merge_spans(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    ordered = sorted(spans)
    merged: list[list[int]] = []
    for start, end in ordered:
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return [(start, end) for start, end in merged]


def _strip_dangling(text: str) -> str:
    """Trim stray connectors left behind after removing filter phrases."""
    previous = None
    while previous != text:
        previous = text
        text = re.sub(rf"^{_CONNECTORS}\s+", "", text, flags=re.IGNORECASE)
        text = re.sub(rf"\s+{_CONNECTORS}$", "", text, flags=re.IGNORECASE)
        text = text.strip(" \t,.;:-")
    return text


# --- extraction entry point ---------------------------------------------------
def extract_filters(query: str) -> ParsedQuery:
    """Parse a user query into metadata filters plus free-text keywords."""
    parsed = ParsedQuery()
    spans: list[tuple[int, int]] = []

    def take(match: re.Match) -> None:
        spans.append(match.span())

    # --- years -------------------------------------------------------------
    m = _DECADE_4_RE.search(query)
    if m:
        if parsed.year_min is None and parsed.year_exact is None:
            year = int(m.group(1))
            parsed.year_min, parsed.year_max = year, year + 9
        take(m)
    else:
        m = _DECADE_2_RE.search(query)
        if m:
            yy = int(m.group(1))
            start = (2000 if yy <= 19 else 1900) + yy
            if parsed.year_min is None and parsed.year_exact is None:
                parsed.year_min, parsed.year_max = start, start + 9
            take(m)

    m = _BETWEEN_RE.search(query)
    if m:
        lo, hi = sorted((int(m.group(1)), int(m.group(2))))
        if parsed.year_min is None and parsed.year_exact is None:
            parsed.year_min, parsed.year_max = lo, hi
        take(m)

    m = _AFTER_RE.search(query)
    if m:
        if parsed.year_min is None and parsed.year_exact is None:
            parsed.year_min = int(m.group(1)) + 1
        take(m)

    m = _SINCE_RE.search(query)
    if m:
        if parsed.year_min is None and parsed.year_exact is None:
            parsed.year_min = int(m.group(1))
        take(m)

    m = _FROM_RE.search(query)
    if m:
        if parsed.year_min is None and parsed.year_max is None and parsed.year_exact is None:
            parsed.year_exact = int(m.group(1))
        take(m)

    m = _BEFORE_RE.search(query)
    if m:
        if parsed.year_max is None and parsed.year_exact is None:
            parsed.year_max = int(m.group(1)) - 1
        take(m)

    m = _UNTIL_RE.search(query)
    if m:
        if parsed.year_max is None and parsed.year_exact is None:
            parsed.year_max = int(m.group(1))
        take(m)

    if parsed.year_min is None and parsed.year_max is None and parsed.year_exact is None:
        m = _BARE_YEAR_RE.search(query)
        if m:
            parsed.year_exact = int(m.group(1))
            take(m)

    # --- people ------------------------------------------------------------
    for match in _STARRING_RE.finditer(query):
        parsed.people.extend(_split_names(match.group(1)))
        take(match)
    for match in _DIRECTED_RE.finditer(query):
        parsed.people.extend(_split_names(match.group(1)))
        take(match)

    # --- genres ------------------------------------------------------------
    for genre in GENRE_KEYWORDS:
        pattern = rf"\b{genre_match_regex(genre)}\b"
        match = re.search(pattern, query, re.IGNORECASE)
        if match and not _overlaps_any(spans, match.span()):
            parsed.genres.append(genre)
            take(match)

    # --- origins -------------------------------------------------------------
    for alias, canonical in ORIGIN_ALIASES.items():
        pattern = rf"\b{keyword_pattern(alias)}\b"
        match = re.search(pattern, query, re.IGNORECASE)
        if match and not _overlaps_any(spans, match.span()):
            parsed.origin = canonical
            take(match)

    # --- people de-duplication (keep first occurrence order) -----------------
    seen: set[str] = set()
    parsed.people = [p for p in parsed.people if not (p.lower() in seen or seen.add(p.lower()))]

    # --- free text: query with all matched filter spans removed --------------
    parts: list[str] = []
    last = 0
    for start, end in _merge_spans(spans):
        parts.append(query[last:start])
        last = end
    parts.append(query[last:])
    free = re.sub(r"\s+", " ", "".join(parts)).strip()
    free = _strip_dangling(free)
    kept = [token for token in _TOKEN_RE.findall(free.lower()) if token not in _NOISE_WORDS]
    parsed.free_text = " ".join(kept)
    return parsed
