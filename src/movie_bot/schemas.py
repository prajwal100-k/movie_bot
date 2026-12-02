"""Pydantic request/response models for the web API."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=2000)


class MovieResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    title: str
    release_year: int
    origin: str
    director: str
    cast: str
    genre: str
    wiki_page: str
    score: float
    snippet: str


class PinnedFilters(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    genres: list[str] = Field(default_factory=list)
    year_min: int | None = None
    year_max: int | None = None
    year_exact: int | None = None
    origin: str | None = None
    people: list[str] = Field(default_factory=list)


class ChatState(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    top_k: int
    pinned: PinnedFilters


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    query_summary: str = ""
    results: list[MovieResult] = Field(default_factory=list)
    state: ChatState
    should_exit: bool = False
