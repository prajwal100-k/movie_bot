"""Central configuration for the movie plot retrieval bot.

Paths, cleaning thresholds, index settings and the domain vocabularies
used to understand natural-language queries all live here.
"""

from __future__ import annotations

import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# NOTE: the raw CSV ships inside a directory that shares its file name, so the
# real file sits one level deeper: data/wiki_movie_plots_deduped.csv/<file>
RAW_CSV_PATH = (
    PROJECT_ROOT / "data" / "wiki_movie_plots_deduped.csv" / "wiki_movie_plots_deduped.csv"
)
PROCESSED_CSV_PATH = PROJECT_ROOT / "data" / "processed" / "movies_clean.csv"
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
INDEX_PATH = ARTIFACTS_DIR / "tfidf_index.joblib"
POSTER_CACHE_DIR = ARTIFACTS_DIR / "posters"

# Raw column name -> normalized column name.
COLUMN_RENAMES = {
    "Release Year": "release_year",
    "Title": "title",
    "Origin/Ethnicity": "origin",
    "Director": "director",
    "Cast": "cast",
    "Genre": "genre",
    "Wiki Page": "wiki_page",
    "Plot": "plot",
}

# ---------------------------------------------------------------------------
# Cleaning / filtering rules
# ---------------------------------------------------------------------------
MIN_PLOT_CHARS = 200  # plots shorter than this are too thin for retrieval
FILL_VALUE = "Unknown"  # used for missing cast / director values

# ---------------------------------------------------------------------------
# TF-IDF index
# ---------------------------------------------------------------------------
NGRAM_RANGE = (1, 2)  # unigrams + bigrams so phrases like "time travel" hit
MIN_DF = 2  # ignore terms appearing in fewer than 2 documents
MAX_FEATURES = 500_000  # cap vocabulary size to bound memory
TITLE_BOOST = 3  # title repeated N times in the corpus text
GENRE_BOOST = 2  # genre repeated N times in the corpus text

# ---------------------------------------------------------------------------
# Search / display
# ---------------------------------------------------------------------------
TOP_K_DEFAULT = 10
TOP_K_MAX = 50
SNIPPET_WINDOW_WORDS = 45

# ---------------------------------------------------------------------------
# Posters (Wikipedia page images, cached locally)
# ---------------------------------------------------------------------------
POSTERS_ENABLED = os.getenv("MOVIE_BOT_POSTERS", "1").strip().lower() not in {
    "0",
    "false",
    "off",
    "no",
}
POSTER_THUMB_SIZE = 500  # requested Wikipedia thumbnail width in pixels
POSTER_TIMEOUT_SECONDS = 5
POSTER_MAX_BYTES = 8 * 1024 * 1024
POSTER_USER_AGENT = "MoviePlotBot/0.1 (local personal project)"

# ---------------------------------------------------------------------------
# Domain vocabularies (aligned with the dataset's actual values)
# ---------------------------------------------------------------------------
# Genre keywords understood in queries. Spaces and hyphens inside a keyword
# are matched flexibly ("sci-fi", "sci fi", "kung fu", "kung-fu" ...).
GENRE_KEYWORDS = (
    "action",
    "adventure",
    "animation",
    "animated",
    "biography",
    "comedy",
    "crime",
    "documentary",
    "drama",
    "family",
    "fantasy",
    "film noir",
    "noir",
    "history",
    "historical",
    "horror",
    "kung fu",
    "martial arts",
    "musical",
    "mystery",
    "romance",
    "romantic",
    "science fiction",
    "sci-fi",
    "spy",
    "sports",
    "supernatural",
    "suspense",
    "teen",
    "thriller",
    "war",
    "western",
)

# Genre keywords that appear under several spellings in the dataset; every
# variant is matched both when parsing queries and when filtering rows.
GENRE_VARIANTS = {
    "sci-fi": ("sci-fi", "sci fi", "science fiction", "science-fiction"),
    "science fiction": ("sci-fi", "sci fi", "science fiction", "science-fiction"),
    "kung fu": ("kung fu", "kung-fu"),
    "martial arts": ("martial arts", "martial-arts"),
    "film noir": ("film noir", "film-noir", "noir"),
}

# Informal origin words -> exact `origin` column values in the dataset.
# Longer aliases are listed before shorter ones that they contain.
ORIGIN_ALIASES = {
    "south korean": "South_Korean",
    "korean": "South_Korean",
    "hong kong": "Hong Kong",
    "hongkong": "Hong Kong",
    "american": "American",
    "america": "American",
    "usa": "American",
    "british": "British",
    "britain": "British",
    "uk": "British",
    "bollywood": "Bollywood",
    "tamil": "Tamil",
    "telugu": "Telugu",
    "malayalam": "Malayalam",
    "kannada": "Kannada",
    "marathi": "Marathi",
    "punjabi": "Punjabi",
    "bengali": "Bengali",
    "assamese": "Assamese",
    "japanese": "Japanese",
    "chinese": "Chinese",
    "canadian": "Canadian",
    "australian": "Australian",
    "russian": "Russian",
    "turkish": "Turkish",
    "egyptian": "Egyptian",
    "filipino": "Filipino",
    "malaysian": "Malaysian",
    "maldivian": "Maldivian",
    "bangladeshi": "Bangladeshi",
}
