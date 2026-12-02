"""Search engine: metadata pre-filtering + TF-IDF ranking + plot snippets."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

from movie_bot import indexer
from movie_bot.config import (
    INDEX_PATH,
    PROCESSED_CSV_PATH,
    SNIPPET_WINDOW_WORDS,
    TOP_K_DEFAULT,
)
from movie_bot.filters import ParsedQuery, genre_match_regex

if TYPE_CHECKING:  # pragma: no cover
    from scipy.sparse import spmatrix
    from sklearn.feature_extraction.text import TfidfVectorizer

_STRIP_CHARS = ".,;:!?()[]'\""


@dataclass
class SearchResult:
    """One ranked movie, with a plot snippet for display."""

    title: str
    release_year: int
    origin: str
    director: str
    cast: str
    genre: str
    wiki_page: str
    score: float
    snippet: str


def extract_highlight_terms(free_text: str) -> set[str]:
    """Content words from the free-text part of the query."""
    tokens = re.findall(r"[a-z0-9']+", free_text.lower())
    return {t for t in tokens if len(t) > 2 and t not in ENGLISH_STOP_WORDS}


def build_snippet(
    plot: str,
    terms: set[str],
    window: int = SNIPPET_WINDOW_WORDS,
) -> str:
    """Return the plot window that best matches the query terms."""
    words = str(plot).split()
    if not words:
        return ""
    if len(words) <= window:
        return " ".join(words)

    normalized = [w.lower().strip(_STRIP_CHARS) for w in words]
    step = max(1, window // 3)
    starts = list(range(0, len(words) - window + 1, step))
    final_start = len(words) - window
    if final_start not in starts:
        starts.append(final_start)
    best_i, best_score = 0, -1
    for i in starts:
        score = sum(1 for w in normalized[i : i + window] if w in terms)
        if score > best_score:
            best_i, best_score = i, score

    start = max(0, best_i - 3)
    end = min(len(words), start + window + 6)
    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(words) else ""
    return f"{prefix}{' '.join(words[start:end])}{suffix}"


def highlight(text: str, terms: set[str], use_color: bool = True) -> str:
    """Bold the query terms inside ``text`` when colors are enabled."""
    if not terms:
        return text
    pattern = re.compile(
        r"\b(" + "|".join(re.escape(t) for t in sorted(terms, key=len, reverse=True)) + r")\b",
        re.IGNORECASE,
    )
    if use_color:
        return pattern.sub(lambda m: f"\x1b[1m{m.group(0)}\x1b[0m", text)
    return text


# --- engine ---------------------------------------------------------------------
class MovieSearchEngine:
    """TF-IDF retrieval over the filtered movie dataframe.

    Rows of ``matrix`` correspond one-to-one with ``df`` rows (positional).
    """

    def __init__(self, df: pd.DataFrame, vectorizer: TfidfVectorizer, matrix: spmatrix) -> None:
        self.df = df.reset_index(drop=True)
        self.vectorizer = vectorizer
        self.matrix = matrix

    @classmethod
    def build(cls, df: pd.DataFrame, **vectorizer_kwargs) -> MovieSearchEngine:
        vectorizer, matrix = indexer.build_index(df, **vectorizer_kwargs)
        return cls(df, vectorizer, matrix)

    def save(self, path=INDEX_PATH) -> None:
        indexer.save_index(self.vectorizer, self.matrix, path)

    @classmethod
    def load(cls, df: pd.DataFrame | None = None, path=INDEX_PATH) -> MovieSearchEngine:
        """Load the saved index; ``df`` may be supplied to avoid a re-read."""
        if df is None:
            df = pd.read_csv(PROCESSED_CSV_PATH, index_col="movie_id")
        vectorizer, matrix = indexer.load_index(path)
        return cls(df, vectorizer, matrix)

    def _candidate_positions(self, pq: ParsedQuery) -> np.ndarray:
        """Boolean mask over df rows for every active metadata filter."""
        df = self.df
        mask = np.ones(len(df), dtype=bool)
        years = df["release_year"].to_numpy()

        if pq.year_exact is not None:
            mask &= years == pq.year_exact
        else:
            if pq.year_min is not None:
                mask &= years >= pq.year_min
            if pq.year_max is not None:
                mask &= years <= pq.year_max

        for genre in pq.genres:
            mask &= (
                df["genre"]
                .str.contains(rf"\b{genre_match_regex(genre)}\b", case=False, na=False, regex=True)
                .to_numpy(dtype=bool)
            )

        if pq.origin:
            mask &= df["origin"].str.lower().eq(pq.origin.lower()).to_numpy(dtype=bool)

        for person in pq.people:
            # regex=False: pandas escapes the pattern itself, so pass the raw
            # name (pre-escaping would double-escape spaces and break matching).
            in_cast = df["cast"].str.contains(person, case=False, na=False, regex=False)
            in_dir = df["director"].str.contains(person, case=False, na=False, regex=False)
            mask &= (in_cast | in_dir).to_numpy(dtype=bool)

        return np.flatnonzero(mask)

    def search(self, pq: ParsedQuery, top_k: int = TOP_K_DEFAULT) -> list[SearchResult]:
        """Rank candidates; metadata-only queries fall back to year order."""
        positions = self._candidate_positions(pq)
        if positions.size == 0:
            return []

        ranked: list[tuple[int, float]] = []
        if pq.free_text.strip():
            query_vec = self.vectorizer.transform([pq.free_text]).T  # (features, 1)
            if positions.size * 2 < self.matrix.shape[0]:
                sims = self.matrix[positions].dot(query_vec).toarray().ravel()
            else:
                sims = self.matrix.dot(query_vec).toarray().ravel()[positions]
            top_local = np.argsort(-sims, kind="stable")[:top_k]
            ranked = [(int(positions[i]), float(sims[i])) for i in top_local if sims[i] > 0]
        if not ranked:
            # No free text, or no candidate mentions the keywords: fall back to
            # newest-first ordering over the filtered candidates.
            years = self.df["release_year"].to_numpy()[positions]
            order = np.argsort(-years, kind="stable")[:top_k]
            ranked = [(int(positions[i]), 0.0) for i in order]

        terms = extract_highlight_terms(pq.free_text)
        results: list[SearchResult] = []
        for pos, score in ranked:
            row = self.df.iloc[pos]
            results.append(
                SearchResult(
                    title=str(row["title"]),
                    release_year=int(row["release_year"]),
                    origin=str(row["origin"]),
                    director=str(row["director"]),
                    cast=str(row["cast"]),
                    genre=str(row["genre"]),
                    wiki_page=str(row["wiki_page"]),
                    score=score,
                    snippet=build_snippet(row["plot"], terms),
                )
            )
        return results
