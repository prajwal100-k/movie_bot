"""Interactive command-line chat loop for the movie retrieval bot."""

from __future__ import annotations

import argparse
import sys

from movie_bot.bootstrap import load_dataset, load_engine
from movie_bot.chat import ChatSession
from movie_bot.filters import ParsedQuery
from movie_bot.search import MovieSearchEngine, extract_highlight_terms, highlight


# --- display, bootstrap and REPL -------------------------------------------------
def _print_results(results, pq: ParsedQuery) -> None:
    use_color = sys.stdout.isatty()
    terms = extract_highlight_terms(pq.free_text)
    header = f"  {len(results)} result(s) - {pq.summary()}"
    print("\n" + "-" * max(len(header), 40))
    print(header)
    if not results:
        print("  Try fewer filters or different keywords.")
        return
    for i, r in enumerate(results, 1):
        print(f"\n{i}. {r.title} ({r.release_year})  score {r.score:.3f}")
        print(f"   {r.genre} | dir. {r.director} | {r.origin}")
        cast = r.cast if len(r.cast) <= 90 else r.cast[:87] + "..."
        print(f"   cast: {cast}")
        print("   " + highlight(r.snippet, terms, use_color))
        print(f"   {r.wiki_page}")


def _repl(engine: MovieSearchEngine) -> None:
    session = ChatSession(engine)
    print("=" * 70)
    print(f" Movie Plot Bot - offline search over {len(engine.df):,} movie plots")
    print(" Ask in plain English, e.g.: horror movies from the 80s about ghosts")
    print(" /help for commands - /quit to exit")
    print("=" * 70)
    while True:
        try:
            line = input("\nYou> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            return
        if not line:
            continue
        turn = session.handle(line)
        if turn.should_exit:
            print(turn.reply)
            return
        if line.startswith("/"):
            print(turn.reply)
            continue
        _print_results(turn.results, turn.parsed or ParsedQuery())


def main(argv=None) -> None:
    argp = argparse.ArgumentParser(
        prog="movie_bot",
        description="Offline retrieval chatbot over Wikipedia movie plots (no LLM).",
    )
    argp.add_argument("--rebuild", action="store_true", help="force a full index rebuild")
    args = argp.parse_args(argv)

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    df = load_dataset()
    engine = load_engine(df, force_rebuild=args.rebuild)
    _repl(engine)
