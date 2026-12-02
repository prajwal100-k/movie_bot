"""Tests for the cleaning/filtering pipeline."""

import pandas as pd

from movie_bot.preprocessing import clean_text, normalize_genre, preprocess


def test_clean_text_strips_citations_and_whitespace():
    assert clean_text("Boom [1].\r\nNext [b] line.") == "Boom . Next line."
    assert clean_text("A  lot   of spaces.") == "A lot of spaces."


def test_clean_text_keeps_nan():
    assert pd.isna(clean_text(float("nan")))


def test_normalize_genre():
    assert normalize_genre(" Action , Sci-Fi , action ") == "action, sci-fi"
    assert normalize_genre("") == "unknown"
    assert normalize_genre(float("nan")) == "unknown"


def _raw_frame() -> pd.DataFrame:
    long_plot = "A hero rises against the invaders and saves the village. " * 6
    return pd.DataFrame(
        {
            "Release Year": [2000, 2000, 1990, 2010],
            "Title": ["Alpha", "Alpha", "Beta", "Gamma"],
            "Origin/Ethnicity": ["American", "American", "British", "Bollywood"],
            "Director": ["Dir One", "Dir One", "Dir Two", None],
            "Cast": [None, "Someone", "Other", "Zed"],
            "Genre": ["Horror", "Horror", "Drama", "Crime Drama"],
            "Wiki Page": ["w1", "w1", "w2", "w3"],
            "Plot": [long_plot + " He wins.[2]", long_plot, "tiny", long_plot],
        }
    )


def test_preprocess_filters_and_fills():
    cleaned, report = preprocess(_raw_frame())

    assert report.rows_in == 4
    assert report.rows_out == 2
    assert report.dropped_short_plots == 1
    assert report.dropped_duplicates == 1
    assert report.filled_missing == {"cast": 1, "director": 1}

    assert list(cleaned["title"]) == ["Alpha", "Gamma"]
    assert cleaned.loc[0, "cast"] == "Unknown"
    assert cleaned.loc[1, "director"] == "Unknown"
    assert cleaned["genre"].tolist() == ["horror", "crime drama"]
    assert "[2]" not in cleaned.loc[0, "plot"]
    assert "\n" not in cleaned.loc[0, "plot"]
