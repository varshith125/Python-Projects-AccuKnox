"""
SQLite storage for book records.

This module is responsible for:
    1. Opening a connection to the SQLite database file.
    2. Creating the books table if it does not exist.
    3. Inserting books with parameterized SQL (safe from SQL injection).
    4. Preventing duplicate books using the UNIQUE external_id column.
    5. Reading all stored books back.
"""

import os
import sqlite3

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS books (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    title            TEXT NOT NULL,
    author           TEXT,
    publication_year INTEGER,
    external_id      TEXT UNIQUE
)
"""

# "OR IGNORE" tells SQLite to silently skip a row whose external_id
# already exists, instead of raising an error.
INSERT_BOOK_SQL = """
INSERT OR IGNORE INTO books (title, author, publication_year, external_id)
VALUES (?, ?, ?, ?)
"""

SELECT_ALL_BOOKS_SQL = """
SELECT id, title, author, publication_year, external_id
FROM books
ORDER BY title
"""


class DatabaseError(Exception):
    """Raised when a database operation fails."""


def get_connection(db_path):
    """
    Open a connection to the SQLite database at db_path.

    The parent folder is created if it does not exist. The caller is
    responsible for closing the connection (main.py does this in a
    finally block).
    """
    try:
        folder = os.path.dirname(db_path)
        if folder:
            os.makedirs(folder, exist_ok=True)

        connection = sqlite3.connect(db_path)
        # Lets us read columns by name, e.g. row["title"].
        connection.row_factory = sqlite3.Row
        return connection
    except (sqlite3.Error, OSError) as error:
        raise DatabaseError(f"Could not open database: {error}") from None


def create_table(connection):
    """Create the books table if it does not already exist."""
    try:
        with connection:  # commits on success, rolls back on error
            connection.execute(CREATE_TABLE_SQL)
    except sqlite3.Error as error:
        raise DatabaseError(f"Could not create table: {error}") from None


def insert_books(connection, books):
    """
    Insert a list of books in a single transaction.

    Books whose external_id is already stored are ignored.

    Args:
        connection: An open sqlite3 connection.
        books: List of dictionaries from api_client.parse_books().

    Returns:
        The number of new rows actually inserted.
    """
    inserted_count = 0
    try:
        # One transaction for the whole batch: either all valid rows are
        # saved, or (if an error happens) none are.
        with connection:
            for book in books:
                cursor = connection.execute(
                    INSERT_BOOK_SQL,
                    (
                        book["title"],
                        book["author"],
                        book["publication_year"],
                        book["external_id"],
                    ),
                )
                # rowcount is 1 if inserted, 0 if ignored as a duplicate.
                inserted_count += cursor.rowcount
    except sqlite3.Error as error:
        raise DatabaseError(f"Could not insert books: {error}") from None

    return inserted_count


def fetch_all_books(connection):
    """Return all stored books as a list of sqlite3.Row objects."""
    try:
        return connection.execute(SELECT_ALL_BOOKS_SQL).fetchall()
    except sqlite3.Error as error:
        raise DatabaseError(f"Could not read books: {error}") from None
