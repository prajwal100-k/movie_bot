"""Entry point for the Movie Plot retrieval chatbot.

Usage:
    python main.py              # interactive session (builds index on first run)
    python main.py --rebuild    # force-rebuild the TF-IDF index
    python main.py --help
"""

import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from movie_bot.cli import main  # noqa: E402

if __name__ == "__main__":
    main()
