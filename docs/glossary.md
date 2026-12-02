# Glossary

- **ChatSession**: One conversation. Holds the search engine reference, the
  result limit (`top_k`), and the pinned filters. Created per browser
  `session_id`; evicted from the in-memory store when the store is full.
- **ChatTurn**: Transport-agnostic outcome of one message: reply text, optional
  `ParsedQuery`, ranked `SearchResult`s, a state snapshot, and `should_exit`.
- **Command**: A message beginning with `/` (`/help`, `/top`, `/genre`, `/year`,
  `/origin`, `/clear`, `/quit`). Commands mutate the session and return no
  results.
- **Pinned filter**: A filter set by a command that persists across later
  queries until `/clear`, `/quit`, or the session expires.
- **Inline filter**: A filter extracted from the current message (for example
  "from the 80s" or "starring Tom Hanks"). Inline filters win over pinned ones.
- **Free text**: The part of a message left after filters and noise words are
  removed. It is matched by TF-IDF against titles, genres, credits, and plots.
- **Candidate set**: Dataset rows that pass the metadata filters before TF-IDF
  ranking. With no free text, candidates fall back to newest-first order.
- **Snippet**: The plot window that best matches the query terms.
- **SessionStore**: Bounded, lock-protected, in-memory map from session id to
  `ChatSession`. Not persisted.
- **MovieResult**: HTTP representation of a `SearchResult` returned by
  `POST /api/chat`.
- **Poster cache**: On-disk store of Wikipedia page images under
  `artifacts/posters/`, keyed by a hash of the article title. Served by
  `GET /api/poster`.
- **Poster fallback**: A deterministic CSS poster (title, year, hue derived from
  the title) rendered when a film has no cached or available Wikipedia image.
- **Results panel**: The right-hand pane showing the latest search result set as
  a poster grid. It is only replaced by search turns, not by commands.
- **Sidebar filter**: A pinned filter shown as a pill in the left rail. Clear
  removes all pinned filters through `/clear`; `top_k` is shown but is not a
  pinned filter.
