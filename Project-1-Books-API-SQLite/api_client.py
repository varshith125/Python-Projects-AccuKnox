"""
API client for the Open Library Subjects API.

This module is responsible for:
    1. Sending the HTTP GET request to Open Library.
    2. Handling network, HTTP and JSON errors.
    3. Converting the raw JSON response into clean book dictionaries.

Example API URL:
    https://openlibrary.org/subjects/science_fiction.json?limit=10
"""

import requests

BASE_URL = "https://openlibrary.org/subjects/{subject}.json"
DEFAULT_TIMEOUT_SECONDS = 10


class BookAPIError(Exception):
    """Raised when book data cannot be fetched or understood."""


def fetch_books(subject="science_fiction", limit=10,
                timeout=DEFAULT_TIMEOUT_SECONDS):
    """
    Fetch raw book data for a subject from the Open Library API.

    Args:
        subject: Open Library subject name, e.g. "science_fiction".
        limit: Maximum number of books to request.
        timeout: Seconds to wait for the server before giving up.

    Returns:
        The decoded JSON response as a Python dictionary.

    Raises:
        BookAPIError: If the request fails, the server returns an error
            status code, or the response is not valid JSON.
    """
    url = BASE_URL.format(subject=subject)
    params = {"limit": limit}

    try:
        response = requests.get(url, params=params, timeout=timeout)
        # Raises requests.HTTPError for 4xx / 5xx status codes.
        response.raise_for_status()
    except requests.exceptions.Timeout:
        raise BookAPIError(
            f"Request timed out after {timeout} seconds.") from None
    except requests.exceptions.ConnectionError:
        raise BookAPIError(
            "Could not connect to Open Library. "
            "Check your internet connection.") from None
    except requests.exceptions.HTTPError as error:
        raise BookAPIError(
            f"Open Library returned HTTP status "
            f"{error.response.status_code}.") from None
    except requests.exceptions.RequestException as error:
        # Any other problem raised by the requests library.
        raise BookAPIError(f"Request failed: {error}") from None

    try:
        return response.json()
    except ValueError:
        raise BookAPIError(
            "Open Library returned a response that is not valid JSON."
        ) from None


def parse_books(data):
    """
    Convert the raw API response into a list of clean book dictionaries.

    Records without a title or without an external identifier are skipped,
    because the database needs both (title is NOT NULL and external_id is
    what prevents duplicates).

    Args:
        data: The dictionary returned by fetch_books().

    Returns:
        A tuple (books, skipped_count) where books is a list of
        dictionaries with the keys: title, author, publication_year,
        external_id.

    Raises:
        BookAPIError: If the response does not have the expected structure.
    """
    if not isinstance(data, dict) or not isinstance(data.get("works"), list):
        raise BookAPIError(
            "Unexpected API response format: 'works' list not found.")

    books = []
    skipped_count = 0

    for work in data["works"]:
        if not isinstance(work, dict):
            skipped_count += 1
            continue

        title = _clean_text(work.get("title"))
        external_id = _clean_text(work.get("key"))

        # Title and identifier are required; skip the record otherwise.
        if not title or not external_id:
            skipped_count += 1
            continue

        books.append({
            "title": title,
            "author": _extract_authors(work.get("authors")),
            "publication_year": _extract_year(work.get("first_publish_year")),
            "external_id": external_id,
        })

    return books, skipped_count


def _clean_text(value):
    """Return a stripped string, or None if the value is empty or not text."""
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _extract_authors(authors):
    """
    Join all author names into one string, e.g. "Author A, Author B".

    Returns None when no author information is available.
    """
    if not isinstance(authors, list):
        return None

    names = []
    for author in authors:
        if isinstance(author, dict):
            name = _clean_text(author.get("name"))
            if name:
                names.append(name)

    return ", ".join(names) if names else None


def _extract_year(year):
    """Return the publication year as an int, or None if it is invalid."""
    # bool is a subclass of int in Python, so exclude it explicitly.
    if isinstance(year, int) and not isinstance(year, bool):
        return year
    if isinstance(year, str) and year.strip().isdigit():
        return int(year.strip())
    return None
