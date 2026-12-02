"""Conversation layer shared by the CLI and the web API.

Everything here is transport-agnostic: commands mutate a ``ChatSession`` and
return a ``ChatTurn`` describing what happened. The CLI prints the turn; the
web server serializes it to JSON.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from movie_bot.config import ORIGIN_ALIASES, TOP_K_DEFAULT, TOP_K_MAX
from movie_bot.filters import ParsedQuery, extract_filters
from movie_bot.search import MovieSearchEngine, SearchResult

HELP_TEXT = """\
Commands:
  /help              show this help
  /top <N>           show N results per query (default 10)
  /genre <name>      pin a genre filter (e.g. /genre horror)
  /year <a> [b]      pin a year filter (/year 1994 or /year 1990 1999)
  /origin <name>     pin an origin filter (e.g. /origin bollywood)
  /clear             clear pinned filters
  /quit              end the session (also /exit)

Query language (inline, per message):
  years   "the 80s", "1994", "from 1999", "after 2010", "between 1980 and 1990"
  genres  "horror", "sci-fi", "crime drama", "romantic comedy", ...
  origins "bollywood", "american", "japanese", "south korean", ...
  people  "starring Tom Hanks", "directed by Steven Spielberg"
  free    everything else is matched against titles, credits and plots
"""


@dataclass
class SessionState:
    """Filters pinned via slash-commands; they persist across queries."""

    top_k: int = TOP_K_DEFAULT
    pinned: ParsedQuery = field(default_factory=ParsedQuery)

    def copy(self) -> SessionState:
        """Return an independent snapshot so callers cannot mutate the session."""
        return SessionState(top_k=self.top_k, pinned=_copy_query(self.pinned))


def _copy_query(pq: ParsedQuery) -> ParsedQuery:
    return ParsedQuery(
        free_text=pq.free_text,
        year_min=pq.year_min,
        year_max=pq.year_max,
        year_exact=pq.year_exact,
        genres=list(pq.genres),
        origin=pq.origin,
        people=list(pq.people),
    )


def merged_query(pinned: ParsedQuery, inline: ParsedQuery) -> ParsedQuery:
    """Inline filters win over pinned ones; free text comes from the message."""
    return ParsedQuery(
        free_text=inline.free_text,
        year_min=inline.year_min if inline.year_min is not None else pinned.year_min,
        year_max=inline.year_max if inline.year_max is not None else pinned.year_max,
        year_exact=inline.year_exact if inline.year_exact is not None else pinned.year_exact,
        genres=inline.genres or pinned.genres,
        origin=inline.origin or pinned.origin,
        people=inline.people or pinned.people,
    )


@dataclass
class ChatTurn:
    """Result of handling one chat message."""

    reply: str
    results: list[SearchResult] = field(default_factory=list)
    parsed: ParsedQuery | None = None
    query_summary: str = ""
    state: SessionState = field(default_factory=SessionState)
    should_exit: bool = False


def apply_command(line: str, state: SessionState) -> tuple[str, bool]:
    """Execute a slash command, mutating ``state``.

    Returns ``(reply, should_exit)``. Unknown commands are handled but return
    a hint rather than raising.
    """
    parts = line.split()
    cmd = parts[0].lower()
    rest = parts[1:]

    if cmd in {"/quit", "/exit"}:
        return "Bye!", True
    if cmd == "/help":
        return HELP_TEXT, False
    if cmd == "/top":
        if rest and rest[0].isdigit():
            state.top_k = max(1, min(int(rest[0]), TOP_K_MAX))
            return f"Showing up to {state.top_k} results per query", False
        return "Usage: /top <N>", False
    if cmd == "/genre":
        if rest:
            state.pinned.genres = [" ".join(rest).lower()]
            return f"Pinned genre: {state.pinned.genres[0]}", False
        return "Usage: /genre <name>", False
    if cmd == "/origin":
        if rest:
            name = " ".join(rest).lower()
            state.pinned.origin = ORIGIN_ALIASES.get(name, name.title())
            return f"Pinned origin: {state.pinned.origin}", False
        return "Usage: /origin <name>", False
    if cmd == "/year":
        years = [p for p in rest if p.isdigit()]
        if len(years) == 1:
            state.pinned.year_exact = int(years[0])
            state.pinned.year_min = state.pinned.year_max = None
            return f"Pinned year: {years[0]}", False
        if len(years) >= 2:
            state.pinned.year_min, state.pinned.year_max = int(years[0]), int(years[1])
            state.pinned.year_exact = None
            return f"Pinned years: {years[0]}-{years[1]}", False
        return "Usage: /year 1994 | /year 1990 1999", False
    if cmd == "/clear":
        state.pinned = ParsedQuery()
        return "Cleared pinned filters", False
    return "Unknown command - try /help", False


class ChatSession:
    """One conversation: pinned filters, result count, and the search engine."""

    def __init__(self, engine: MovieSearchEngine, state: SessionState | None = None) -> None:
        self.engine = engine
        self.state = state or SessionState()

    def handle(self, message: str) -> ChatTurn:
        message = message.strip()
        if not message:
            return ChatTurn(
                reply="Type a question about movies, or /help for commands.",
                state=self.state.copy(),
            )

        if message.startswith("/"):
            reply, should_exit = apply_command(message, self.state)
            if should_exit:
                self.state = SessionState()
            return ChatTurn(reply=reply, state=self.state.copy(), should_exit=should_exit)

        inline = extract_filters(message)
        pq = merged_query(self.state.pinned, inline)
        results = self.engine.search(pq, top_k=self.state.top_k)
        if results:
            reply = f"Found {len(results)} result(s) — {pq.summary()}"
        else:
            reply = f"No results — {pq.summary()}. Try fewer filters or different keywords."
        return ChatTurn(
            reply=reply,
            results=results,
            parsed=pq,
            query_summary=pq.summary(),
            state=self.state.copy(),
        )
