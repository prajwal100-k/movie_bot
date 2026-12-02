"""Load and validate the raw Wiki Movie Plots CSV."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from movie_bot.config import COLUMN_RENAMES, RAW_CSV_PATH

EXPECTED_COLUMNS = set(COLUMN_RENAMES)


def load_raw_csv(path: Path = RAW_CSV_PATH) -> pd.DataFrame:
    """Read the raw dataset and validate that every expected column exists."""
    if not path.exists():
        raise FileNotFoundError(
            f"Raw dataset not found at '{path}'. "
            "Place the Wiki Movie Plots CSV under data/ and try again."
        )
    df = pd.read_csv(path)
    missing = EXPECTED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(
            f"Dataset '{path.name}' is missing expected columns: {sorted(missing)}. "
            f"Found columns: {list(df.columns)}"
        )
    return df
