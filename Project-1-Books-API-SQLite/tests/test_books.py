"""
Tests for the Book Data Collector.

The API is never called for real: requests.get is replaced with a mock,
so these tests run offline and always give the same result. Database tests
use a temporary file provided by pytest's tmp_path fixture.

Run from the project folder with:
    python -m pytest -v
"""

import os
import sys
from unittest.mock import Mock, patch

import pytest
import requests

# Make the project folder importable (api_client.py, database.py).
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from api_client import BookAPIError, fetch_books, parse_books  # noqa: E402
from database import (create_table, fetch_all_books,  # noqa: E402
                      get_connection, insert_books)


# ---------------------------------------------------------------------------
# Sample data and fixtures
# ---------------------------------------------------------------------------

SAMPLE_RESPONSE = {
    "works": [
        {
            "key": "/works/OL1W",
            "title": "Frankenstein",
            "authors": [{"name": "Mary Shelley"}],
            "first_publish_year": 1818,
        },
        {
            "key": "/works/OL2W",
            "title": "Good Omens",
            "authors": [{"name": "Terry Pratchett"}, {"name": "Neil Gaiman"}],
            "first_publish_year": 1990,
        },
        {
            # Missing author and missing year: kept, stored as NULL.
            "key": "/works/OL3W",
            "title": "Anonymous Tales",
        },
        {
            # Missing title: skipped.
            "key": "/works/OL4W",
            "authors": [{"name": "Someone"}],
        },
        {
            # Missing external identifier: skipped.
            "title": "No Identifier",
            "authors": [{"name": "Someone Else"}],
        },
    ]
}


@pytest.fixture
def connection(tmp_path):
    """Provide an open connection to a fresh temporary database."""
    conn = get_connection(str(tmp_path / "test_books.db"))
    create_table(conn)
    yield conn
    conn.close()


def make_book(external_id, title="A Book", author="An Author", year=2000):
    """Build a book dictionary in the same format parse_books() returns."""
    return {
        "title": title,
        "author": author,
        "publication_year": year,
        "external_id": external_id,
    }


# ---------------------------------------------------------------------------
# parse_books(): JSON processing
# ---------------------------------------------------------------------------

def test_parse_valid_book():
    books, _ = parse_books(SAMPLE_RESPONSE)
    assert books[0] == {
        "title": "Frankenstein",
        "author": "Mary Shelley",
        "publication_year": 1818,
        "external_id": "/works/OL1W",
    }


def test_parse_multiple_authors_are_joined():
    books, _ = parse_books(SAMPLE_RESPONSE)
    assert books[1]["author"] == "Terry Pratchett, Neil Gaiman"


def test_parse_missing_author_and_year_become_none():
    books, _ = parse_books(SAMPLE_RESPONSE)
    assert books[2]["author"] is None
    assert books[2]["publication_year"] is None


def test_parse_skips_missing_title_and_missing_identifier():
    books, skipped_count = parse_books(SAMPLE_RESPONSE)
    titles = [book["title"] for book in books]
    assert len(books) == 3
    assert skipped_count == 2
    assert "No Identifier" not in titles


def test_parse_skips_blank_title():
    data = {"works": [{"key": "/works/OL9W", "title": "   "}]}
    books, skipped_count = parse_books(data)
    assert books == []
    assert skipped_count == 1


def test_parse_invalid_year_becomes_none():
    data = {"works": [{"key": "/works/OL9W", "title": "Book",
                       "first_publish_year": "unknown"}]}
    books, _ = parse_books(data)
    assert books[0]["publication_year"] is None


def test_parse_empty_works_list():
    books, skipped_count = parse_books({"works": []})
    assert books == []
    assert skipped_count == 0


@pytest.mark.parametrize("bad_data", [{}, {"works": "not a list"}, [], None])
def test_parse_unexpected_format_raises_error(bad_data):
    with pytest.raises(BookAPIError):
        parse_books(bad_data)


# ---------------------------------------------------------------------------
# fetch_books(): API calls and error handling (requests.get is mocked)
# ---------------------------------------------------------------------------

@patch("api_client.requests.get")
def test_fetch_books_success(mock_get):
    mock_response = Mock()
    mock_response.json.return_value = SAMPLE_RESPONSE
    mock_response.raise_for_status.return_value = None
    mock_get.return_value = mock_response

    data = fetch_books(subject="science_fiction", limit=5)

    assert data == SAMPLE_RESPONSE
    # Check the request was built correctly and a timeout was used.
    args, kwargs = mock_get.call_args
    assert args[0] == "https://openlibrary.org/subjects/science_fiction.json"
    assert kwargs["params"] == {"limit": 5}
    assert kwargs["timeout"] > 0


@patch("api_client.requests.get")
def test_fetch_books_timeout(mock_get):
    mock_get.side_effect = requests.exceptions.Timeout()
    with pytest.raises(BookAPIError, match="timed out"):
        fetch_books()


@patch("api_client.requests.get")
def test_fetch_books_connection_error(mock_get):
    mock_get.side_effect = requests.exceptions.ConnectionError()
    with pytest.raises(BookAPIError, match="Could not connect"):
        fetch_books()


@patch("api_client.requests.get")
def test_fetch_books_http_error(mock_get):
    mock_response = Mock(status_code=500)
    mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError(
        response=mock_response)
    mock_get.return_value = mock_response

    with pytest.raises(BookAPIError, match="500"):
        fetch_books()


@patch("api_client.requests.get")
def test_fetch_books_invalid_json(mock_get):
    mock_response = Mock()
    mock_response.raise_for_status.return_value = None
    mock_response.json.side_effect = ValueError("bad json")
    mock_get.return_value = mock_response

    with pytest.raises(BookAPIError, match="not valid JSON"):
        fetch_books()


# ---------------------------------------------------------------------------
# database.py: storage and retrieval
# ---------------------------------------------------------------------------

def test_create_table_is_safe_to_run_twice(connection):
    # The fixture already created the table once.
    create_table(connection)
    assert fetch_all_books(connection) == []


def test_insert_and_fetch_books(connection):
    books = [make_book("/works/A", title="Alpha"),
             make_book("/works/B", title="Beta")]

    inserted = insert_books(connection, books)
    rows = fetch_all_books(connection)

    assert inserted == 2
    assert [row["title"] for row in rows] == ["Alpha", "Beta"]
    assert rows[0]["external_id"] == "/works/A"


def test_duplicate_books_are_not_inserted_twice(connection):
    books = [make_book("/works/A"), make_book("/works/B")]

    first_insert = insert_books(connection, books)
    second_insert = insert_books(connection, books)

    assert first_insert == 2
    assert second_insert == 0
    assert len(fetch_all_books(connection)) == 2


def test_missing_author_and_year_stored_as_null(connection):
    insert_books(connection, [make_book("/works/A", author=None, year=None)])
    row = fetch_all_books(connection)[0]
    assert row["author"] is None
    assert row["publication_year"] is None


def test_title_with_quotes_is_stored_safely(connection):
    # Parameterized queries handle quotes without breaking the SQL.
    title = "Robert'); DROP TABLE books;--"
    insert_books(connection, [make_book("/works/A", title=title)])
    assert fetch_all_books(connection)[0]["title"] == title


def test_full_flow_from_api_response_to_database(connection):
    books, _ = parse_books(SAMPLE_RESPONSE)
    inserted = insert_books(connection, books)
    assert inserted == 3
    assert len(fetch_all_books(connection)) == 3
