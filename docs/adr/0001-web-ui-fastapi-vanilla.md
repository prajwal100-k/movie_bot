# ADR 0001: Web UI with FastAPI and a vanilla frontend

- Status: Accepted
- Date: 2026-11-05

## Context

The bot is an offline TF-IDF retrieval system with a working CLI. It needs a
minimal webpage for conversation without duplicating the query/command logic
that already lives in `movie_bot.cli`, and without introducing a frontend build
pipeline for a single-screen app.

## Decision

- Serve the API and static assets from one FastAPI process (`movie_bot.server`).
- Extract the transport-agnostic conversation logic into `movie_bot.chat`, used
  by both the CLI and the HTTP API.
- Keep session state in-process per browser `session_id` (with an LRU-style
  cap), mirroring the CLI's pinned filters and `top_k`.
- Build the UI with plain HTML, CSS, and ES modules. No bundler, no framework.
- Return structured JSON (`ChatResponse`) and render movie result cards in the
  browser with DOM APIs and `textContent`.

## Consequences

- One command runs the whole app: `uvicorn movie_bot.server:app --app-dir src`.
- Sessions are lost on restart and the app is single-process. Acceptable for
  local use; a shared store would be needed for multi-user deployment.
- The UI has no build step, but also no component framework or client routing.
- `cli.py` remains a thin printing layer over the shared service.

## Alternatives considered

- **React/Vite frontend:** better component workflow, disproportionate setup for
  one screen.
- **Streamlit/Gradio:** fastest prototype, weaker control over semantics,
  accessibility, and a real static page.
- **SSE streaming:** lower latency feel for long-running generation, but search
  is synchronous and fast enough for request/response JSON.
