"""Tests for the Wikipedia poster resolver, cache, and API endpoint."""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from movie_bot.posters import PosterService, parse_wiki_title
from movie_bot.search import MovieSearchEngine
from movie_bot.server import create_app

PAGE = "https://en.wikipedia.org/wiki/Some_Film"
IMAGE = b"\xff\xd8\xff\xe0fake-jpeg"


class FakeSource:
    """Stand-in for the MediaWiki adapter; never touches the network."""

    def __init__(
        self,
        image_url: str | None = "https://upload.wikimedia.org/some-film.jpg",
        payload: bytes = IMAGE,
        content_type: str = "image/jpeg",
    ) -> None:
        self.image_url = image_url
        self.payload = payload
        self.content_type = content_type
        self.error: Exception | None = None
        self.find_calls = 0
        self.download_calls = 0

    def find(self, title: str) -> str | None:
        self.find_calls += 1
        if self.error:
            raise self.error
        return self.image_url

    def download(self, url: str) -> tuple[bytes, str]:
        self.download_calls += 1
        return self.payload, self.content_type


def test_parse_wiki_title():
    assert parse_wiki_title(PAGE) == "Some Film"
    assert parse_wiki_title("https://en.wikipedia.org/wiki/Am%C3%A9lie") == "Amélie"
    assert (
        parse_wiki_title("https://en.wikipedia.org/w/index.php?title=Some_Film")
        == "Some Film"
    )

    with pytest.raises(ValueError):
        parse_wiki_title("https://evil.example/wiki/Some_Film")
    with pytest.raises(ValueError):
        parse_wiki_title("https://en.wikipedia.org/wiki/")


def test_poster_is_cached(tmp_path):
    source = FakeSource()
    service = PosterService(source, cache_dir=tmp_path)

    first = service.get(PAGE)
    second = service.get(PAGE)

    assert first is not None
    assert first == second
    assert first.read_bytes() == IMAGE
    assert source.find_calls == 1
    assert source.download_calls == 1


def test_missing_image_is_negatively_cached(tmp_path):
    source = FakeSource(image_url=None)
    service = PosterService(source, cache_dir=tmp_path)

    assert service.get(PAGE) is None
    assert service.get(PAGE) is None
    assert source.find_calls == 1


def test_transient_find_error_is_not_negatively_cached(tmp_path):
    source = FakeSource()
    source.error = OSError("network down")
    service = PosterService(source, cache_dir=tmp_path)

    assert service.get(PAGE) is None

    source.error = None
    assert service.get(PAGE) is not None
    assert source.find_calls == 2


def test_unsupported_content_type_is_cached_as_missing(tmp_path):
    source = FakeSource(content_type="text/html")
    service = PosterService(source, cache_dir=tmp_path)

    assert service.get(PAGE) is None
    assert list(tmp_path.glob("*.missing"))


def test_disabled_service_does_not_fetch(tmp_path):
    source = FakeSource()
    service = PosterService(source, cache_dir=tmp_path, enabled=False)

    assert service.get(PAGE) is None
    assert source.find_calls == 0


def _tiny_engine() -> MovieSearchEngine:
    df = pd.DataFrame(
        {
            "release_year": [1999],
            "title": ["Some Film"],
            "origin": ["American"],
            "director": ["A Director"],
            "cast": ["An Actor"],
            "genre": ["drama"],
            "wiki_page": [PAGE],
            "plot": ["A sufficiently long plot about a film for the test corpus."],
        }
    )
    return MovieSearchEngine.build(df, min_df=1, max_features=None)


def test_poster_endpoint_serves_image(tmp_path):
    app = create_app(
        engine=_tiny_engine(),
        poster_service=PosterService(FakeSource(), cache_dir=tmp_path),
    )

    with TestClient(app) as client:
        response = client.get("/api/poster", params={"wiki_page": PAGE})

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert response.content == IMAGE


def test_poster_endpoint_rejects_non_wikipedia_url(tmp_path):
    app = create_app(
        engine=_tiny_engine(),
        poster_service=PosterService(FakeSource(), cache_dir=tmp_path),
    )

    with TestClient(app) as client:
        response = client.get(
            "/api/poster", params={"wiki_page": "https://evil.example/wiki/Some_Film"}
        )

    assert response.status_code == 400


def test_poster_endpoint_returns_404_without_image(tmp_path):
    app = create_app(
        engine=_tiny_engine(),
        poster_service=PosterService(FakeSource(image_url=None), cache_dir=tmp_path),
    )

    with TestClient(app) as client:
        response = client.get("/api/poster", params={"wiki_page": PAGE})

    assert response.status_code == 404
