"""Tests for the shared conversation layer."""

import pandas as pd

from movie_bot.chat import ChatSession, SessionState, merged_query
from movie_bot.filters import ParsedQuery
from movie_bot.search import MovieSearchEngine


def _make_engine() -> MovieSearchEngine:
    df = pd.DataFrame(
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
    return MovieSearchEngine.build(df, min_df=1, max_features=None)


def test_query_returns_results_and_summary():
    session = ChatSession(_make_engine())
    turn = session.handle("haunted house ghosts")
    assert turn.results
    assert turn.results[0].title == "Haunted House Horror"
    assert "text:" in turn.query_summary
    assert turn.state.top_k == 10


def test_top_command_clamps():
    session = ChatSession(_make_engine())
    turn = session.handle("/top 999")
    assert session.state.top_k == 50
    assert "50" in turn.reply


def test_pinned_genre_applies():
    session = ChatSession(_make_engine())
    session.handle("/genre horror")
    turn = session.handle("movies from the 80s")
    assert [result.title for result in turn.results] == ["Haunted House Horror"]


def test_inline_filters_override_pinned():
    merged = merged_query(ParsedQuery(genres=["horror"]), ParsedQuery(genres=["drama"]))
    assert merged.genres == ["drama"]


def test_year_origin_and_clear_commands():
    session = ChatSession(_make_engine())

    assert "Pinned year" in session.handle("/year 1990 1999").reply
    assert session.state.pinned.year_min == 1990
    assert session.state.pinned.year_max == 1999

    assert "Pinned origin" in session.handle("/origin bollywood").reply
    assert session.state.pinned.origin == "Bollywood"

    assert "Cleared" in session.handle("/clear").reply
    assert session.state.pinned == ParsedQuery()


def test_unknown_and_blank_messages():
    session = ChatSession(_make_engine())
    assert "Unknown command" in session.handle("/nope").reply
    assert "Type a question" in session.handle("   ").reply


def test_quit_resets_state():
    session = ChatSession(_make_engine())
    session.handle("/genre horror")
    turn = session.handle("/quit")
    assert turn.should_exit is True
    assert session.state.pinned == ParsedQuery()


def test_snapshot_is_independent():
    state = SessionState()
    state.pinned.genres.append("horror")
    snapshot = state.copy()
    state.pinned.genres.append("drama")
    assert snapshot.pinned.genres == ["horror"]
