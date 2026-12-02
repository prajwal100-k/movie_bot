# Movie Plot Bot

Offline TF-IDF movie plot search with a web UI. No LLM, no account, no tracking.

## Quick start

```bash
cd /mnt/c/Users/prajw/movie_bot
./.venv/Scripts/python.exe -m uvicorn movie_bot.server:app --app-dir src --reload
```

Open `http://127.0.0.1:8000` in your browser.

## Requirements

- Python 3.13+
- The virtual environment at `.venv` (already created with dependencies)

## Project structure

```
movie_bot/
├── src/movie_bot/        # Python package (search, chat, server, etc.)
├── web/                  # Vanilla HTML/CSS/JS frontend (no build step)
├── data/                 # Movie plot dataset (CSV)
├── artifacts/            # TF-IDF index + cached Wikipedia posters
├── tests/                # Pytest suite
└── docs/                 # ADRs and glossary
```

## Development

Run tests:
```bash
./.venv/Scripts/python.exe -m pytest -q
```

Lint:
```bash
./.venv/Scripts/python.exe -m ruff check .
```

## Environment variables

| Variable | Default | Description |
|----------|---------|-------------|
| `MOVIE_BOT_POSTERS` | `1` | Set to `0` to disable Wikipedia poster fetching |

## How it works

- CLI and web share `movie_bot.chat` (transport-agnostic conversation layer)
- TF-IDF index built from `data/processed/movies_clean.csv` (run `python main.py --rebuild` to regenerate)
- Posters lazily fetched from Wikipedia page images and cached under `artifacts/posters/`