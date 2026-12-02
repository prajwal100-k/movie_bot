"""API tests using a tiny in-memory engine (no dataset/artifacts needed)."""

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from movie_bot.search import MovieSearchEngine
from movie_bot.server import create_app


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


@pytest.fixture()
def client():
    app = create_app(engine=_make_engine())
    with TestClient(app) as test_client:
        yield test_client


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "movies": 3}


def test_chat_returns_results(client):
    response = client.post(
        "/api/chat", json={"session_id": "s1", "message": "haunted house ghosts"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["session_id"] == "s1"
    assert data["results"][0]["title"] == "Haunted House Horror"
    assert data["state"]["top_k"] == 10


def test_commands_update_state(client):
    response = client.post("/api/chat", json={"session_id": "s2", "message": "/top 5"})
    assert response.json()["state"]["top_k"] == 5

    response = client.post("/api/chat", json={"session_id": "s2", "message": "/genre horror"})
    assert response.json()["state"]["pinned"]["genres"] == ["horror"]

    response = client.post("/api/chat", json={"session_id": "s2", "message": "movies from the 80s"})
    data = response.json()
    assert [movie["title"] for movie in data["results"]] == ["Haunted House Horror"]


def test_sessions_are_isolated(client):
    client.post("/api/chat", json={"session_id": "a", "message": "/genre horror"})
    response = client.post("/api/chat", json={"session_id": "b", "message": "/help"})
    assert response.json()["state"]["pinned"]["genres"] == []


def test_invalid_request_returns_422(client):
    response = client.post("/api/chat", json={"session_id": "s3", "message": ""})
    assert response.status_code == 422


def test_index_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
