"""Tests for natural-language filter extraction."""

from movie_bot.filters import extract_filters


def test_decade_and_genre():
    parsed = extract_filters("classic horror movies from the 90s")
    assert parsed.genres == ["horror"]
    assert (parsed.year_min, parsed.year_max) == (1990, 1999)
    assert "horror" not in parsed.free_text.lower()
    assert "90s" not in parsed.free_text.lower()


def test_two_digit_decade_recent_maps_to_2000s():
    parsed = extract_filters("action movies from the 10s")
    assert (parsed.year_min, parsed.year_max) == (2010, 2019)


def test_exact_year_from_phrase():
    parsed = extract_filters("a comedy in 1994")
    assert parsed.year_exact == 1994


def test_between_years():
    parsed = extract_filters("comedies between 1980 and 1990")
    assert (parsed.year_min, parsed.year_max) == (1980, 1990)


def test_after_year_is_exclusive():
    parsed = extract_filters("bollywood films after 2000 about cricket")
    assert parsed.origin == "Bollywood"
    assert parsed.year_min == 2001
    assert "cricket" in parsed.free_text


def test_before_year():
    parsed = extract_filters("old horror movies before 1960")
    assert parsed.year_max == 1959
    assert parsed.year_min is None


def test_starring_and_directed_by():
    parsed = extract_filters("movies starring Tom Hanks and Meg Ryan directed by Steven Spielberg")
    assert "Tom Hanks" in parsed.people
    assert "Meg Ryan" in parsed.people
    assert "Steven Spielberg" in parsed.people


def test_sci_fi_genre_variants():
    parsed = extract_filters("sci-fi movies about robots")
    # Either spelling may win the extraction; both match the same rows.
    assert parsed.genres and parsed.genres[0] in {"sci-fi", "science fiction"}
    assert "robots" in parsed.free_text


def test_noise_words_removed_from_free_text():
    parsed = extract_filters("horror movies")
    assert parsed.free_text == ""
    assert parsed.genres == ["horror"]


def test_plain_keywords_have_no_filters():
    parsed = extract_filters("haunted house on a hill")
    assert parsed.free_text == "haunted house on a hill"
    assert not parsed.genres
    assert parsed.year_min is None and parsed.year_max is None and parsed.year_exact is None
    assert parsed.origin is None and not parsed.people
