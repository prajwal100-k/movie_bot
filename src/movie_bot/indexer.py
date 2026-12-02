"""Build, persist and load the TF-IDF retrieval index."""

from __future__ import annotations

from typing import TYPE_CHECKING

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from movie_bot.config import (
    GENRE_BOOST,
    INDEX_PATH,
    MAX_FEATURES,
    MIN_DF,
    NGRAM_RANGE,
    TITLE_BOOST,
)

if TYPE_CHECKING:  # pragma: no cover
    import pandas as pd


def build_corpus_text(df: pd.DataFrame) -> list[str]:
    """Weighted corpus: title x TITLE_BOOST, genre x GENRE_BOOST, then rest.

    Repeating a field's text raises its term frequency inside TF-IDF, which
    effectively boosts title and genre matches over plot-only matches.
    """
    parts = (
        (df["title"] + " ") * TITLE_BOOST
        + (df["genre"] + " ") * GENRE_BOOST
        + df["director"]
        + " "
        + df["cast"]
        + " "
        + df["plot"]
    )
    return parts.astype(str).tolist()


def build_index(
    df: pd.DataFrame,
    *,
    ngram_range=NGRAM_RANGE,
    min_df=MIN_DF,
    max_features=MAX_FEATURES,
):
    """Fit a TF-IDF vectorizer over the corpus and return (vectorizer, matrix)."""
    vectorizer = TfidfVectorizer(
        ngram_range=ngram_range,
        min_df=min_df,
        max_features=max_features,
        sublinear_tf=True,
        stop_words="english",
        dtype=np.float32,
    )
    matrix = vectorizer.fit_transform(build_corpus_text(df))
    return vectorizer, matrix


def save_index(vectorizer, matrix, path=INDEX_PATH) -> None:
    """Persist the fitted index next to the project (gitignored artifacts/)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"vectorizer": vectorizer, "matrix": matrix}, path)


def load_index(path=INDEX_PATH):
    """Load a previously saved (vectorizer, matrix) pair."""
    blob = joblib.load(path)
    return blob["vectorizer"], blob["matrix"]
