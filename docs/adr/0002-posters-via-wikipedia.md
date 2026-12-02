# ADR 0002: Posters from Wikipedia page images with a local cache

- Status: Accepted
- Date: 2026-11-11

## Context

The UI was text-only. The dataset contains no poster URLs, only Wikipedia
article links (`wiki_page`). Adding poster art is the largest visual improvement
available without changing the retrieval dataset.

Real poster APIs (TMDB, OMDb) provide better coverage but require an API key,
network calls, and title/year matching. The app is otherwise offline and has no
account system or build pipeline.

## Decision

- Resolve a poster lazily from the article's MediaWiki page image
  (`prop=pageimages`) using the existing `wiki_page` value.
- Fetch and cache images on the server, not in the browser:
  - only `en.wikipedia.org` page URLs are accepted;
  - only `upload.wikimedia.org` image URLs are downloaded;
  - downloads have a timeout, byte limit, and content-type allowlist;
  - successful images are stored in `artifacts/posters/` with an atomic write;
  - missing images are stored as negative cache markers.
- Expose the cache through `GET /api/poster?wiki_page=...`, served by FastAPI
  with long-lived cache headers.
- Let the browser fall back to a deterministic CSS poster (title, year, hue
  derived from the title) when no image exists.
- Keep `MOVIE_BOT_POSTERS=0` as an escape hatch for fully offline use.

## Consequences

- Search stays offline; poster loading is optional and cached after the first
  request. The footer copy must make that distinction clear.
- Wikipedia page images are often, but not always, the film poster. Coverage is
  uneven and some articles use logos or stills.
- Cached images are not committed (`artifacts/` is gitignored). Poster copyright
  remains with the original rights holders; the UI keeps a Wikipedia link for
  attribution.
- Wikimedia rate limits are mitigated by lazy loading, negative caching, and a
  per-article lock that prevents duplicate concurrent fetches.

## Alternatives considered

- **TMDB/OMDb integration:** better posters, but adds a key, a network
  dependency, and ambiguous title/year matching for a local demo.
- **CSS-only posters:** fully offline, but not the visual payoff of real art.
- **Client-side Wikipedia fetching:** exposes CORS and rate-limit behavior to
  every browser and prevents a shared on-disk cache.
