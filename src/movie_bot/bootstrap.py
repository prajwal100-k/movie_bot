"""Shared dataset and retrieval-index bootstrap for the CLI and web app."""

from __future__ import annotations

import pandas as pd

from movie_bot.config import INDEX_PATH, PROCESSED_CSV_PATH
from movie_bot.preprocessing import run_pipeline
from movie_bot.search import MovieSearchEngine


def load_dataset() -> pd.DataFrame:
    """Read the cleaned dataset, rebuilding it from the raw CSV if needed."""
    if PROCESSED_CSV_PATH.exists():
        df = pd.read_csv(PROCESSED_CSV_PATH, index_col="movie_id")
        return df.reset_index(drop=True)
    print("No filtered dataset found - running the cleaning pipeline ...")
    df, report = run_pipeline()
    print(report)
    return df


def load_engine(df: pd.DataFrame, force_rebuild: bool = False) -> MovieSearchEngine:
    """Load the persisted TF-IDF index, rebuilding it when necessary."""
    if not force_rebuild:
        try:
            engine = MovieSearchEngine.load(df=df)
            if engine.matrix.shape[0] == len(df):
                return engine
            print("  Index size mismatch - rebuilding ...")
        except FileNotFoundError:
            pass
    print(f"  Building TF-IDF index over {len(df):,} movies (first run takes a bit) ...")
    engine = MovieSearchEngine.build(df)
    engine.save()
    print(
        f"  Index built: {engine.matrix.shape[0]:,} docs x "
        f"{engine.matrix.shape[1]:,} terms -> {INDEX_PATH.name}"
    )
    return engine


def load_engine_from_disk(force_rebuild: bool = False) -> MovieSearchEngine:
    """Convenience wrapper: load the dataset and its index."""
    return load_engine(load_dataset(), force_rebuild=force_rebuild)
