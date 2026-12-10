"""
Book Data Collector - application entry point.

Workflow:
    1. Fetch books from the Open Library API.
    2. Validate and clean the JSON records.
    3. Store them in a local SQLite database (duplicates are skipped).
    4. Read all stored books back and display them with a summary.

Run with:
    python main.py
"""

import os
import sys

from api_client import BookAPIError, fetch_books, parse_books
from database import (DatabaseError, create_table, fetch_all_books,
                      get_connection, insert_books)

SUBJECT = "science_fiction"
BOOK_LIMIT = 10

# Store the database next to this file, regardless of where the
# command is run from.
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(PROJECT_DIR, "data", "books.db")


def shorten(text, width):
    """Cut text to the given width, adding '...' if it was too long."""
    return text if len(text) <= width else text[:width - 3] + "..."


def display_books(rows):
    """Print stored books as a simple table."""
    if not rows:
        print("No books stored in the database.")
        return

    print(f"{'No.':<4} {'Title':<45} {'Author':<30} {'Year':<6}")
    print("-" * 88)
    for number, row in enumerate(rows, start=1):
        title = shorten(row["title"], 45)
        author = shorten(row["author"] or "Unknown", 30)
        year = row["publication_year"] or "N/A"
        print(f"{number:<4} {title:<45} {author:<30} {year!s:<6}")


def main():
    """Run the complete fetch -> store -> display workflow."""
    print(f"Fetching up to {BOOK_LIMIT} '{SUBJECT}' books "
          f"from Open Library...\n")

    # Steps 1-2: fetch and validate data from the API.
    try:
        raw_data = fetch_books(subject=SUBJECT, limit=BOOK_LIMIT)
        books, skipped_count = parse_books(raw_data)
    except BookAPIError as error:
        print(f"API error: {error}")
        return 1

    fetched_count = len(books) + skipped_count

    # Steps 3-6: store and read back using SQLite.
    connection = None
    try:
        connection = get_connection(DB_PATH)
        create_table(connection)
        inserted_count = insert_books(connection, books)
        stored_books = fetch_all_books(connection)
    except DatabaseError as error:
        print(f"Database error: {error}")
        return 1
    finally:
        # Always close the connection, even if an error happened.
        if connection is not None:
            connection.close()

    # Step 7: display results.
    display_books(stored_books)

    print("\nSummary")
    print("-------")
    print(f"Records fetched from API : {fetched_count}")
    print(f"Valid records            : {len(books)}")
    print(f"Skipped (invalid)        : {skipped_count}")
    print(f"Newly inserted           : {inserted_count}")
    print(f"Duplicates ignored       : {len(books) - inserted_count}")
    print(f"Total stored in database : {len(stored_books)}")
    print(f"Database file            : {DB_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
