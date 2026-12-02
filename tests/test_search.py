"""Tests for the search engine (in-memory, no artifacts needed)."""

import pandas as pd

from movie_bot.filters import ParsedQuery, extract_filters
from movie_bot.search import MovieSearchEngine, build_snippet


def _make_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "release_year": [1985, 1999, 2010],
            "title": ["Haunted House Horror", "Space Odyssey Two", "Quiet Town Drama"],
            "origin": ["American", "British", "American"],
            "director": ["A Director", "B Director", "C Director"],
            "cast": ["Ann Bee", "Cy Dee", "Eff Gee"],
            "genre": ["horror", "sci-fi", "drama"],
            "wiki_page": ["u1", "u2", "u3"],
            "plot": [
                "A haunted house terrifies a family in this horror classic about ghosts.",
                "Astronauts travel through deep space and encounter a strange monolith.",
                "A quiet drama about family and loss in a small town.",
            ],
        }
    )


def _engine() -> MovieSearchEngine:
    # min_df=1 / max_features=None so the tiny corpus still produces features.
    return MovieSearchEngine.build(_make_df(), min_df=1, max_features=None)


def test_semantic_ranking():
    results = _engine().search(extract_filters("haunted house ghosts"), top_k=3)
    assert results[0].title == "Haunted House Horror"
    assert results[0].score > 0
    assert "haunted" in results[0].snippet.lower()


def test_genre_and_year_filters():
    engine = _engine()
    parsed = ParsedQuery(genres=["horror"], year_min=1980, year_max=1990)
    results = engine.search(parsed, top_k=5)
    assert [r.title for r in results] == ["Haunted House Horror"]


def test_metadata_only_sorted_by_year_desc():
    engine = _engine()
    results = engine.search(ParsedQuery(origin="American"), top_k=5)
    years = [r.release_year for r in results]
    assert years == sorted(years, reverse=True)
    assert len(results) == 2


def test_no_match_returns_empty():
    engine = _engine()
    assert engine.search(ParsedQuery(year_exact=1899)) == []


def test_text_with_no_matches_falls_back_to_year_order():
    engine = _engine()
    parsed = ParsedQuery(people=["Ann Bee"], free_text="zzzunknownword")
    results = engine.search(parsed, top_k=5)
    assert [r.title for r in results] == ["Haunted House Horror"]


def test_build_snippet_picks_relevant_window():
    long_plot = "filler words about nothing much at all. " * 30
    long_plot += "The haunted house scene is the best part of the movie."
    snippet = build_snippet(long_plot, {"haunted", "house"})
    assert "haunted house" in snippet.lower()
