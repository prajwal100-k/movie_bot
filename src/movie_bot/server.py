"""FastAPI app serving the movie bot UI and JSON chat endpoint."""

from __future__ import annotations

import threading
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from movie_bot.bootstrap import load_engine_from_disk
from movie_bot.chat import ChatSession, ChatTurn
from movie_bot.config import POSTERS_ENABLED
from movie_bot.posters import PosterService
from movie_bot.schemas import ChatRequest, ChatResponse, ChatState, MovieResult
from movie_bot.search import MovieSearchEngine

WEB_DIR = Path(__file__).resolve().parents[2] / "web"


class SessionStore:
    """Bounded, in-memory map of session ids to chat sessions.

    Single-process only: state is intentionally not persisted. Oldest sessions
    are evicted once ``max_sessions`` is exceeded.
    """

    def __init__(self, engine: MovieSearchEngine, max_sessions: int = 500) -> None:
        self._engine = engine
        self._max_sessions = max_sessions
        self._sessions: OrderedDict[str, ChatSession] = OrderedDict()
        self._lock = threading.Lock()

    def handle(self, session_id: str, message: str) -> ChatTurn:
        with self._lock:
            session = self._sessions.pop(session_id, None)
            if session is None:
                session = ChatSession(self._engine)
            self._sessions[session_id] = session
            while len(self._sessions) > self._max_sessions:
                self._sessions.popitem(last=False)
            return session.handle(message)


def create_app(
    engine: MovieSearchEngine | None = None,
    max_sessions: int = 500,
    poster_service: PosterService | None = None,
) -> FastAPI:
    """Build the app; pass ``engine`` in tests to avoid loading real artifacts."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.engine = engine or load_engine_from_disk()
        app.state.sessions = SessionStore(app.state.engine, max_sessions=max_sessions)
        app.state.posters = poster_service
        if app.state.posters is None and POSTERS_ENABLED:
            app.state.posters = PosterService()
        yield

    app = FastAPI(title="Movie Plot Bot", version="0.1.0", lifespan=lifespan)

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "movies": len(app.state.engine.df)}

    @app.get("/api/poster")
    async def poster(wiki_page: str = Query(..., max_length=2048)) -> FileResponse:
        if app.state.posters is None:
            raise HTTPException(status_code=404, detail="Posters are disabled")
        try:
            path = await run_in_threadpool(app.state.posters.get, wiki_page)
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        if path is None:
            raise HTTPException(status_code=404, detail="No poster available")
        return FileResponse(
            path,
            headers={"Cache-Control": "public, max-age=31536000, immutable"},
        )

    @app.post("/api/chat", response_model=ChatResponse)
    def chat(request: ChatRequest) -> ChatResponse:
        turn = app.state.sessions.handle(request.session_id, request.message)
        return ChatResponse(
            session_id=request.session_id,
            reply=turn.reply,
            query_summary=turn.query_summary,
            results=[MovieResult.model_validate(result) for result in turn.results],
            state=ChatState.model_validate(turn.state),
            should_exit=turn.should_exit,
        )

    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
    return app


app = create_app()
