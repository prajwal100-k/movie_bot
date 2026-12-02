const SESSION_KEY = "movieBotSessionId";
const WELCOME_TEXT =
  'Ask about plots, genres, decades, origins, or people. Example: "horror movies from the 80s about ghosts". Type /help for commands.';
const DEFAULT_RESULTS_SUMMARY = "Ask a question to see films.";
const TOP_K_MAX = 50;
const TOP_K_DEFAULT = 10;

const chatLog = document.getElementById("chat-log");
const form = document.getElementById("composer");
const input = document.getElementById("message");
const sendButton = document.getElementById("send");
const statePills = document.getElementById("state-pills");
const suggestions = document.getElementById("suggestions");
const datasetMeta = document.getElementById("dataset-meta");
const resultsGrid = document.getElementById("results-grid");
const resultsSummary = document.getElementById("results-summary");
const resultsEmpty = document.getElementById("results-empty");
const resultsCount = document.getElementById("results-count");
const resultsBadge = document.getElementById("results-badge");
const clearFilters = document.getElementById("clear-filters");
const layout = document.querySelector(".layout");
const paneTabs = document.querySelector(".pane-tabs");

const filtersButton = document.getElementById("filters-button");
const filtersCount = document.getElementById("filters-count");
const filtersSheet = document.getElementById("filters-sheet");
const filtersForm = document.getElementById("filters-form");
const filtersClose = document.getElementById("filters-close");
const filtersCancel = document.getElementById("filters-cancel");
const filtersReset = document.getElementById("filters-reset");
const filterGenre = document.getElementById("filter-genre");
const filterYearMode = document.getElementById("filter-year-mode");
const yearExactRow = document.getElementById("filter-year-exact-row");
const yearRangeRow = document.getElementById("filter-year-range-row");
const filterYearExact = document.getElementById("filter-year-exact");
const filterYearFrom = document.getElementById("filter-year-from");
const filterYearTo = document.getElementById("filter-year-to");
const filterOrigin = document.getElementById("filter-origin");
const filterTop = document.getElementById("filter-top");

let sessionId = readSessionId();
let pending = false;
let lastQuery = "";
let currentState = null;

function createId() {
  if (globalThis.crypto && typeof globalThis.crypto.randomUUID === "function") {
    return globalThis.crypto.randomUUID();
  }
  return `session-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

function newSessionId() {
  const id = createId();
  try {
    sessionStorage.setItem(SESSION_KEY, id);
  } catch {
    // sessionStorage can be unavailable (private mode); the id still works
    // for the lifetime of this page.
  }
  return id;
}

function readSessionId() {
  try {
    const stored = sessionStorage.getItem(SESSION_KEY);
    if (stored) return stored;
  } catch {
    // fall through to a fresh id
  }
  return newSessionId();
}

function scrollToBottom() {
  const reduceMotion = window.matchMedia(
    "(prefers-reduced-motion: reduce)",
  ).matches;
  requestAnimationFrame(() => {
    chatLog.lastElementChild?.scrollIntoView({
      block: "end",
      behavior: reduceMotion ? "auto" : "smooth",
    });
  });
}

function addMessage(role, text, { error = false } = {}) {
  const article = document.createElement("article");
  article.className = `msg msg--${role}${error ? " msg--error" : ""}`;

  const avatar = document.createElement("span");
  avatar.className = "msg__avatar";
  avatar.setAttribute("aria-hidden", "true");
  if (role === "user") avatar.textContent = "Y";

  const content = document.createElement("div");
  content.className = "msg__content";

  const meta = document.createElement("div");
  meta.className = "msg__meta";
  meta.textContent = role === "user" ? "You" : "Movie Bot";

  const body = document.createElement("div");
  body.className = "msg__body";
  body.textContent = text;

  content.append(meta, body);
  article.append(avatar, content);
  chatLog.append(article);
  scrollToBottom();
  return article;
}

function showTyping() {
  const article = document.createElement("article");
  article.className = "msg msg--bot msg--typing";
  article.setAttribute("aria-label", "Searching");

  const avatar = document.createElement("span");
  avatar.className = "msg__avatar";
  avatar.setAttribute("aria-hidden", "true");

  const content = document.createElement("div");
  content.className = "msg__content";

  const meta = document.createElement("div");
  meta.className = "msg__meta";
  meta.textContent = "Movie Bot";

  const body = document.createElement("div");
  body.className = "msg__body";
  body.append(document.createTextNode("Searching"));

  const dots = document.createElement("span");
  dots.className = "typing-dots";
  dots.setAttribute("aria-hidden", "true");
  for (let i = 0; i < 3; i += 1) dots.append(document.createElement("span"));
  body.append(dots);

  content.append(meta, body);
  article.append(avatar, content);
  chatLog.append(article);
  scrollToBottom();
  return article;
}

function renderTurn(turn) {
  addMessage("bot", turn.reply);
  if (turn.query_summary) {
    renderResults(turn.results || [], turn.query_summary);
    const hasResults = (turn.results || []).length > 0;
    if (hasResults && window.matchMedia("(max-width: 820px)").matches) {
      setPane("results");
    }
  }
  renderState(turn.state);
}

function renderResults(results, summary) {
  const movies = Array.isArray(results) ? results : [];
  resultsGrid.replaceChildren();
  resultsEmpty.hidden = movies.length > 0;
  resultsCount.textContent = String(movies.length);
  resultsBadge.textContent = String(movies.length);

  if (movies.length === 0) {
    resultsSummary.textContent = summary
      ? `No films matched ${summary}.`
      : "No films matched. Try fewer filters or different keywords.";
    return;
  }

  resultsSummary.textContent = summary
    ? `${filmLabel(movies.length)} · ${summary}`
    : filmLabel(movies.length);

  const maxScore = Math.max(...movies.map((movie) => Number(movie.score) || 0));
  movies.forEach((movie, index) => {
    resultsGrid.append(renderPoster(movie, maxScore, index));
  });
}

function renderSkeletons(count = 8) {
  resultsEmpty.hidden = true;
  resultsGrid.replaceChildren();
  resultsCount.textContent = "…";
  resultsBadge.textContent = "…";

  for (let i = 0; i < count; i += 1) {
    const card = document.createElement("article");
    card.className = "skeleton-card";
    card.setAttribute("aria-hidden", "true");

    const poster = document.createElement("div");
    poster.className = "skeleton-card__poster skeleton";

    const line = document.createElement("div");
    line.className = "skeleton-card__line skeleton";

    const lineShort = document.createElement("div");
    lineShort.className = "skeleton-card__line skeleton-card__line--short skeleton";

    card.append(poster, line, lineShort);
    resultsGrid.append(card);
  }
}

function filmLabel(count) {
  return `${count} ${count === 1 ? "film" : "films"}`;
}

function renderPoster(movie, maxScore, index) {
  const card = document.createElement("article");
  card.className = "poster-card";
  card.style.animationDelay = `${Math.min(index, 12) * 25}ms`;

  const wikiUrl = safeWikiUrl(movie.wiki_page);
  const poster = document.createElement(wikiUrl ? "a" : "div");
  poster.className = "poster";
  const hue = hashHue(movie.title);
  poster.style.setProperty("--poster-hue", String(hue));
  poster.style.setProperty("--poster-hue-2", String((hue + 45) % 360));
  if (wikiUrl) {
    poster.href = wikiUrl;
    poster.target = "_blank";
    poster.rel = "noopener noreferrer";
    poster.setAttribute("aria-label", `Open ${movie.title} on Wikipedia`);
  }

  const fallback = document.createElement("div");
  fallback.className = "poster__fallback";
  fallback.setAttribute("aria-hidden", "true");

  const fallbackTitle = document.createElement("span");
  fallbackTitle.className = "poster__fallback-title";
  fallbackTitle.textContent = movie.title;

  const fallbackYear = document.createElement("span");
  fallbackYear.className = "poster__fallback-year";
  fallbackYear.textContent = String(movie.release_year);
  fallback.append(fallbackTitle, fallbackYear);

  poster.append(fallback);
  if (wikiUrl) poster.append(renderPosterImage(movie, wikiUrl));
  poster.append(renderPosterOverlay(movie, maxScore));

  const meta = document.createElement("div");
  meta.className = "poster-card__meta";

  const title = document.createElement("h3");
  title.className = "poster-card__title";
  if (wikiUrl) {
    const link = document.createElement("a");
    link.href = wikiUrl;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = movie.title;
    title.append(link);
  } else {
    title.append(document.createTextNode(movie.title));
  }

  const score = Number(movie.score);
  if (maxScore > 0 && score > 0) {
    const scoreBadge = document.createElement("span");
    scoreBadge.className = "poster-card__score";
    scoreBadge.textContent = score.toFixed(2);
    scoreBadge.title = "Relevance score";
    title.append(scoreBadge);
  }

  const sub = document.createElement("p");
  sub.className = "poster-card__sub";
  sub.textContent = [movie.release_year, firstGenre(movie.genre)]
    .filter(Boolean)
    .join(" · ");

  meta.append(title, sub);

  if (movie.director && movie.director !== "Unknown") {
    const director = document.createElement("p");
    director.className = "poster-card__dir";
    director.textContent = `Dir. ${movie.director}`;
    meta.append(director);
  }

  card.append(poster, meta);
  return card;
}

function renderPosterImage(movie, wikiUrl) {
  const image = document.createElement("img");
  image.className = "poster__img";
  image.loading = "lazy";
  image.decoding = "async";
  image.alt = `${movie.title} (${movie.release_year}) poster`;
  image.src = `/api/poster?wiki_page=${encodeURIComponent(wikiUrl)}`;
  image.addEventListener("load", () => image.classList.add("is-loaded"));
  image.addEventListener("error", () => image.remove(), { once: true });
  if (image.complete && image.naturalWidth > 0)
    image.classList.add("is-loaded");
  return image;
}

function renderPosterOverlay(movie, maxScore) {
  const overlay = document.createElement("div");
  overlay.className = "poster__overlay";

  const title = document.createElement("span");
  title.className = "poster__overlay-title";
  title.textContent = movie.title;

  const director = document.createElement("span");
  director.className = "poster__overlay-meta";
  director.textContent = `Dir. ${movie.director}`;

  const genre = document.createElement("span");
  genre.className = "poster__overlay-genre";
  genre.textContent = firstGenre(movie.genre);

  const snippet = document.createElement("span");
  snippet.className = "poster__overlay-snippet";
  snippet.textContent = movie.snippet;

  overlay.append(title, director, genre, snippet);

  const score = Number(movie.score);
  if (maxScore > 0 && score > 0) {
    const scoreLine = document.createElement("span");
    scoreLine.className = "poster__score";
    scoreLine.append(document.createTextNode(`match ${score.toFixed(2)}`));

    const meter = document.createElement("span");
    meter.className = "poster__meter";
    meter.setAttribute("aria-hidden", "true");
    const fill = document.createElement("span");
    fill.style.width = `${Math.max(6, (score / maxScore) * 100)}%`;
    meter.append(fill);
    scoreLine.append(meter);
    overlay.append(scoreLine);
  }

  return overlay;
}

function firstGenre(raw) {
  return String(raw || "")
    .split(",")[0]
    .trim();
}

function hashHue(text) {
  let hash = 0;
  for (const char of String(text)) {
    hash = (hash * 31 + char.codePointAt(0)) % 360;
  }
  return hash;
}

function safeWikiUrl(raw) {
  if (!raw) return null;
  try {
    const url = new URL(String(raw));
    const isWiki =
      (url.protocol === "https:" || url.protocol === "http:") &&
      url.hostname === "en.wikipedia.org";
    if (!isWiki) return null;
    url.protocol = "https:";
    return url.href;
  } catch {
    // ignore malformed URLs from the dataset
  }
  return null;
}

function addPill(text, active = false) {
  const pill = document.createElement("span");
  pill.className = `pill${active ? " pill--active" : ""}`;
  pill.textContent = text;
  statePills.append(pill);
}

function pinnedCount(pinned) {
  if (!pinned) return 0;
  let count = 0;
  if (pinned.year_exact != null) count += 1;
  else {
    if (pinned.year_min != null) count += 1;
    if (pinned.year_max != null) count += 1;
  }
  count += (pinned.genres || []).length;
  if (pinned.origin) count += 1;
  count += (pinned.people || []).length;
  return count;
}

function renderState(state) {
  currentState = state || null;
  statePills.replaceChildren();

  if (!state) {
    addPill("no filters");
    clearFilters.disabled = true;
    updateFiltersBadge(0);
    return;
  }

  addPill(`top ${state.top_k}`, true);

  const pinned = state.pinned || {};
  if (pinned.year_exact != null) {
    addPill(`year ${pinned.year_exact}`, true);
  } else {
    if (pinned.year_min != null) addPill(`from ${pinned.year_min}`, true);
    if (pinned.year_max != null) addPill(`until ${pinned.year_max}`, true);
  }
  for (const genre of pinned.genres || []) addPill(`genre ${genre}`, true);
  if (pinned.origin) addPill(`origin ${pinned.origin}`, true);
  for (const person of pinned.people || []) addPill(`person ${person}`, true);

  const count = pinnedCount(pinned);
  if (count === 0) addPill("no pinned filters");
  clearFilters.disabled = count === 0;
  updateFiltersBadge(count);
}

function updateFiltersBadge(count) {
  filtersCount.textContent = String(count);
  filtersCount.hidden = count === 0;
}

function resetResults() {
  resultsGrid.replaceChildren();
  resultsEmpty.hidden = false;
  resultsSummary.textContent = DEFAULT_RESULTS_SUMMARY;
  resultsCount.textContent = "0";
  resultsBadge.textContent = "0";
}

function setBusy(busy) {
  sendButton.disabled = busy;
  sendButton.textContent = busy ? "Searching..." : "Send";
  form.classList.toggle("composer--busy", busy);
}

async function describeError(response) {
  try {
    const data = await response.json();
    if (typeof data.detail === "string") return data.detail;
    if (Array.isArray(data.detail)) {
      return data.detail.map((item) => item.msg || "Invalid input").join("; ");
    }
  } catch {
    // response was not JSON
  }
  return `Request failed (HTTP ${response.status})`;
}

async function postChat(message) {
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, message }),
  });
  if (!response.ok) throw new Error(await describeError(response));
  return response.json();
}

async function sendMessage(rawText, { recordUser = true, silent = false } = {}) {
  const message = String(rawText ?? "").trim();
  if (!message || pending) return;

  pending = true;
  setBusy(true);
  if (!silent) suggestions.classList.add("suggestions--hidden");

  if (recordUser) addMessage("user", message);
  if (recordUser) {
    input.value = "";
    autoGrow();
  }

  const isSearch = !message.startsWith("/");
  if (isSearch) lastQuery = message;
  if (isSearch && !silent) renderSkeletons();

  const typing = silent ? null : showTyping();

  try {
    const turn = await postChat(message);
    typing?.remove();

    if (silent) {
      renderResults(turn.results || [], turn.query_summary || "");
      renderState(turn.state);
    } else {
      renderTurn(turn);
    }

    if (turn.should_exit) {
      sessionId = newSessionId();
      lastQuery = "";
    }
  } catch (error) {
    typing?.remove();
    addMessage("bot", `Could not search: ${error.message}`, { error: true });
    if (isSearch) resetResults();
  } finally {
    pending = false;
    setBusy(false);
    if (recordUser) input.focus();
  }
}

function autoGrow() {
  input.style.height = "auto";
  input.style.height = `${Math.min(input.scrollHeight, 144)}px`;
}

function startNewChat() {
  sessionId = newSessionId();
  lastQuery = "";
  chatLog.replaceChildren();
  renderState(null);
  resetResults();
  suggestions.classList.remove("suggestions--hidden");
  addMessage("bot", WELCOME_TEXT);
  input.value = "";
  autoGrow();
  input.focus();
}

function setPane(pane) {
  layout.classList.toggle("layout--show-chat", pane === "chat");
  layout.classList.toggle("layout--show-results", pane === "results");
  for (const tab of paneTabs.querySelectorAll(".pane-tab")) {
    const active = tab.dataset.pane === pane;
    tab.classList.toggle("is-active", active);
    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
  }
}

/* --- filters --------------------------------------------------------------- */
function updateYearRows() {
  const mode = filterYearMode.value;
  yearExactRow.hidden = mode !== "exact";
  yearRangeRow.hidden = mode !== "range";
}

function originToOption(origin) {
  if (!origin) return "";
  return String(origin).toLowerCase().replace(/_/g, " ");
}

function syncFormFromState() {
  const pinned = currentState?.pinned || {};

  filterGenre.value = (pinned.genres || [])[0] || "";

  if (pinned.year_exact != null) {
    filterYearMode.value = "exact";
    filterYearExact.value = String(pinned.year_exact);
    filterYearFrom.value = "";
    filterYearTo.value = "";
  } else if (pinned.year_min != null || pinned.year_max != null) {
    filterYearMode.value = "range";
    filterYearFrom.value =
      pinned.year_min != null ? String(pinned.year_min) : "";
    filterYearTo.value = pinned.year_max != null ? String(pinned.year_max) : "";
    filterYearExact.value = "";
  } else {
    filterYearMode.value = "any";
    filterYearExact.value = "";
    filterYearFrom.value = "";
    filterYearTo.value = "";
  }

  const originOption = originToOption(pinned.origin);
  filterOrigin.value = Array.from(filterOrigin.options).some(
    (option) => option.value === originOption,
  )
    ? originOption
    : "";

  filterTop.value = String(currentState?.top_k ?? TOP_K_DEFAULT);
  updateYearRows();
}

function buildFilterCommands() {
  const commands = ["/clear"];

  if (filterGenre.value) commands.push(`/genre ${filterGenre.value}`);

  const mode = filterYearMode.value;
  if (mode === "exact") {
    const year = filterYearExact.value.trim();
    if (year) commands.push(`/year ${year}`);
  } else if (mode === "range") {
    const from = filterYearFrom.value.trim();
    const to = filterYearTo.value.trim();
    if (from && to) commands.push(`/year ${from} ${to}`);
  }

  if (filterOrigin.value) commands.push(`/origin ${filterOrigin.value}`);

  const top = Math.min(
    Math.max(Number.parseInt(filterTop.value, 10) || TOP_K_DEFAULT, 1),
    TOP_K_MAX,
  );
  commands.push(`/top ${top}`);

  return commands;
}

function openFilters() {
  syncFormFromState();
  if (typeof filtersSheet.showModal === "function") {
    filtersSheet.showModal();
  } else {
    filtersSheet.setAttribute("open", "");
  }
  filtersButton.setAttribute("aria-expanded", "true");
  filterGenre.focus();
}

function closeFilters() {
  if (typeof filtersSheet.close === "function") {
    filtersSheet.close();
  } else {
    filtersSheet.removeAttribute("open");
  }
  filtersButton.setAttribute("aria-expanded", "false");
}

async function applyFilters(event) {
  event.preventDefault();
  if (pending) return;

  closeFilters();
  pending = true;
  setBusy(true);

  let applied = false;
  try {
    for (const command of buildFilterCommands()) {
      const turn = await postChat(command);
      renderState(turn.state);
    }
    applied = true;
  } catch (error) {
    addMessage("bot", `Could not apply filters: ${error.message}`, {
      error: true,
    });
  } finally {
    pending = false;
    setBusy(false);
  }

  if (!applied) return;

  if (lastQuery) {
    await sendMessage(lastQuery, { recordUser: false, silent: true });
    addMessage("bot", `Filters applied. Showing results for “${lastQuery}”.`);
  } else {
    addMessage("bot", "Filters updated. Ask a question to see results.");
  }
}

async function loadHealth() {
  try {
    const response = await fetch("/api/health");
    if (!response.ok) return;
    const data = await response.json();
    datasetMeta.textContent = `Offline search over ${Number(
      data.movies,
    ).toLocaleString()} movie plots. No account, no tracking.`;
  } catch {
    // keep the static tagline when the API is unavailable
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  sendMessage(input.value);
});

input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    form.requestSubmit();
  }
});

input.addEventListener("input", autoGrow);

document.getElementById("help-button").addEventListener("click", () => {
  sendMessage("/help");
});

document.getElementById("new-chat").addEventListener("click", startNewChat);

clearFilters.addEventListener("click", () => {
  if (!clearFilters.disabled) sendMessage("/clear");
});

suggestions.addEventListener("click", (event) => {
  const button = event.target.closest("[data-query]");
  if (button) sendMessage(button.dataset.query);
});

filtersButton.addEventListener("click", () => {
  if (filtersSheet.open) closeFilters();
  else openFilters();
});

filtersClose.addEventListener("click", closeFilters);
filtersCancel.addEventListener("click", closeFilters);
filterYearMode.addEventListener("change", updateYearRows);

filtersReset.addEventListener("click", () => {
  filterGenre.value = "";
  filterYearMode.value = "any";
  filterYearExact.value = "";
  filterYearFrom.value = "";
  filterYearTo.value = "";
  filterOrigin.value = "";
  filterTop.value = String(TOP_K_DEFAULT);
  updateYearRows();
});

filtersForm.addEventListener("submit", applyFilters);

filtersSheet.addEventListener("close", () => {
  filtersButton.setAttribute("aria-expanded", "false");
  filtersButton.focus();
});

paneTabs.addEventListener("click", (event) => {
  const tab = event.target.closest("[data-pane]");
  if (tab) setPane(tab.dataset.pane);
});

paneTabs.addEventListener("keydown", (event) => {
  if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
  const tabs = [...paneTabs.querySelectorAll(".pane-tab")];
  const current = tabs.findIndex(
    (tab) => tab.getAttribute("aria-selected") === "true",
  );
  const step = event.key === "ArrowRight" ? 1 : -1;
  const next = tabs[(current + step + tabs.length) % tabs.length];
  event.preventDefault();
  setPane(next.dataset.pane);
  next.focus();
});

renderState(null);
resetResults();
addMessage("bot", WELCOME_TEXT);
loadHealth();
input.focus();
