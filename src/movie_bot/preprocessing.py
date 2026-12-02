"""Clean and filter the raw movie-plots dataset.

Produces the filtered dataset that the retrieval index is built from:
``data/processed/movies_clean.csv`` plus a short cleaning report.

Filtering rules (thresholds live in ``movie_bot.config``):
- drop rows whose plot is shorter than ``MIN_PLOT_CHARS`` characters
- drop rows that duplicate an earlier ``(title, release_year)`` pair
- fill missing cast/director values with ``FILL_VALUE``
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

from movie_bot.config import (
    COLUMN_RENAMES,
    FILL_VALUE,
    MIN_PLOT_CHARS,
    PROCESSED_CSV_PATH,
)

_CITATION_RE = re.compile(r"\[\d+\]|\[[a-z]\]|\[citation needed\]", re.IGNORECASE)
_WHITESPACE_RE = re.compile(r"\s+")

_TEXT_COLUMNS = ("title", "director", "cast", "genre", "wiki_page", "plot")


def clean_text(value):
    """Normalize newlines/whitespace and strip Wikipedia citation artifacts."""
    if pd.isna(value):
        return value
    text = str(value)
    text = text.replace("\r\n", " ").replace("\n", " ").replace("\r", " ")
    text = _CITATION_RE.sub("", text)
    return _WHITESPACE_RE.sub(" ", text).strip()


def normalize_genre(value) -> str:
    """Lowercase, split on commas, de-duplicate, and default to 'unknown'."""
    if pd.isna(value) or not str(value).strip():
        return "unknown"
    seen: set[str] = set()
    ordered: list[str] = []
    for part in str(value).split(","):
        part = part.strip().lower()
        if part and part not in seen:
            seen.add(part)
            ordered.append(part)
    return ", ".join(ordered) if ordered else "unknown"


@dataclass
class CleaningReport:
    """Summary of what the cleaning/filtering pass changed."""

    rows_in: int = 0
    rows_out: int = 0
    dropped_short_plots: int = 0
    dropped_duplicates: int = 0
    filled_missing: dict = field(default_factory=dict)

    def __str__(self) -> str:
        lines = [
            f"rows in                  : {self.rows_in:,}",
            f"rows out                 : {self.rows_out:,}",
            f"dropped (plot < {MIN_PLOT_CHARS:>3} chars): {self.dropped_short_plots:,}",
            f"dropped (title+year dup) : {self.dropped_duplicates:,}",
        ]
        for col, count in self.filled_missing.items():
            lines.append(f"filled missing {col:<9}: {count:,}")
        return "\n".join(lines)


def preprocess(df: pd.DataFrame) -> tuple[pd.DataFrame, CleaningReport]:
    """Clean text, normalize columns, apply filters, and deduplicate."""
    df = df.rename(columns=COLUMN_RENAMES).copy()

    for col in _TEXT_COLUMNS:
        df[col] = df[col].map(clean_text)
    df["genre"] = df["genre"].map(normalize_genre)

    filled_missing: dict = {}
    for col in ("cast", "director"):
        missing = int(df[col].isna().sum())
        if missing:
            filled_missing[col] = missing
        df[col] = df[col].fillna(FILL_VALUE).replace("", FILL_VALUE)

    rows_in = len(df)

    short_mask = df["plot"].str.len() < MIN_PLOT_CHARS
    dropped_short = int(short_mask.sum())
    df = df.loc[~short_mask]

    dupe_mask = df.duplicated(subset=["title", "release_year"], keep="first")
    dropped_dupes = int(dupe_mask.sum())
    df = df.loc[~dupe_mask].reset_index(drop=True)

    report = CleaningReport(
        rows_in=rows_in,
        rows_out=len(df),
        dropped_short_plots=dropped_short,
        dropped_duplicates=dropped_dupes,
        filled_missing=filled_missing,
    )
    return df, report


def run_pipeline() -> tuple[pd.DataFrame, CleaningReport]:
    """Load the raw data, clean it, and persist the filtered CSV."""
    from movie_bot.data_loader import load_raw_csv

    raw = load_raw_csv()
    cleaned, report = preprocess(raw)
    PROCESSED_CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    cleaned.to_csv(PROCESSED_CSV_PATH, index_label="movie_id")
    return cleaned, report
