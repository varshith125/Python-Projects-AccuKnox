# Project 1 – Book Data Collector (REST API → SQLite)

## 1. Project Overview

A small command-line Python application that fetches a list of books from the
public **Open Library** REST API, stores them in a local **SQLite** database,
and then reads them back and prints them in the terminal.

## 2. Problem Statement

> **API Data Retrieval and Storage:** Fetch data from an external REST API,
> store it in a local SQLite database, and display the retrieved data. The API
> provides a list of books in JSON format with attributes like title, author,
> and publication year.

## 3. Objectives

1. Fetch book information from an external REST API using HTTP GET.
2. Parse the JSON response.
3. Extract title, author and publication year (plus a unique book identifier).
4. Store the records in SQLite.
5. Retrieve the saved records from SQLite.
6. Display the books and a summary in the terminal.

## 4. Features

- Fetches science-fiction books from Open Library with a 10-second timeout.
- Checks HTTP status codes and validates the JSON structure.
- Handles multiple authors (joined as `"Author A, Author B"`).
- Handles missing author and missing publication year (stored as `NULL`,
  shown as `Unknown` / `N/A`).
- Skips records that have no title or no external identifier.
- Creates the database and table automatically on first run.
- Uses parameterized SQL queries (safe from SQL injection).
- Prevents duplicate records using a `UNIQUE` Open Library work key.
- Inserts each batch inside a single transaction.
- Always closes the database connection, even when an error occurs.
- Shows clear error messages instead of Python tracebacks.
- 22 automated pytest tests that run offline using mocked API responses.

## 5. Technology Stack

| Purpose        | Tool                          |
|----------------|-------------------------------|
| Language       | Python 3 (tested on 3.14.5)   |
| HTTP requests  | `requests`                    |
| Database       | `sqlite3` (Python standard library) |
| Data format    | JSON                          |
| Testing        | `pytest`, `unittest.mock`     |

## 6. Architecture and Workflow

The code is split into three modules, each with one job:

```
                 ┌──────────────────────────┐
                 │         main.py          │   orchestrates the workflow
                 └────────────┬─────────────┘
                              │
          ┌───────────────────┴────────────────────┐
          ▼                                        ▼
┌──────────────────────┐                 ┌──────────────────────┐
│    api_client.py     │                 │     database.py      │
│ fetch_books()        │                 │ get_connection()     │
│ parse_books()        │                 │ create_table()       │
│                      │                 │ insert_books()       │
│                      │                 │ fetch_all_books()    │
└──────────┬───────────┘                 └──────────┬───────────┘
           ▼                                        ▼
   Open Library REST API                     data/books.db (SQLite)
```

**Step-by-step flow when you run `python main.py`:**

1. `fetch_books()` sends
   `GET https://openlibrary.org/subjects/science_fiction.json?limit=10`
   with a timeout and checks the HTTP status code.
2. `parse_books()` reads the `works` list from the JSON and builds clean
   dictionaries: `title`, `author`, `publication_year`, `external_id`.
   Records without a title or identifier are skipped and counted.
3. `get_connection()` opens (or creates) `data/books.db`.
4. `create_table()` creates the `books` table if it does not exist.
5. `insert_books()` inserts all valid books in one transaction using
   `INSERT OR IGNORE`, so books already stored are skipped.
6. `fetch_all_books()` reads every stored book, ordered by title.
7. The connection is closed in a `finally` block.
8. `main.py` prints the books as a table, followed by a summary of fetched,
   valid, skipped, inserted, duplicate and total stored records.

### JSON field mapping

| Database column    | Open Library JSON field          |
|--------------------|----------------------------------|
| `title`            | `works[].title`                  |
| `author`           | `works[].authors[].name` (joined)|
| `publication_year` | `works[].first_publish_year`     |
| `external_id`      | `works[].key` (e.g. `/works/OL138052W`) |

## 7. Folder Structure

```
Project-1-Books-API-SQLite/
│
├── main.py            # Entry point: runs the workflow, prints results
├── api_client.py      # Fetches and parses Open Library data
├── database.py        # SQLite table creation, inserts and reads
├── requirements.txt   # External dependencies
├── README.md          # This file
├── .gitignore         # Ignores cache, virtual env and the generated .db file
├── data/
│   └── .gitkeep       # Keeps the folder in Git; books.db is created here
└── tests/
    └── test_books.py  # Pytest tests (mocked API + temporary database)
```

## 8. Installation

Requirements: Python 3.8 or newer and an internet connection (for the app;
tests run offline).

```bash
cd Project-1-Books-API-SQLite

# Create and activate a virtual environment
python -m venv .venv

# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

## 9. Running the Application

```bash
python main.py
```

The database file is created at `data/books.db`. Running the command again
does not create duplicate rows.

To start with an empty database, delete `data/books.db` and run again.

## 10. Database Schema

```sql
CREATE TABLE IF NOT EXISTS books (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    title            TEXT NOT NULL,
    author           TEXT,
    publication_year INTEGER,
    external_id      TEXT UNIQUE
);
```

| Column             | Type    | Notes                                         |
|--------------------|---------|-----------------------------------------------|
| `id`               | INTEGER | Auto-generated primary key                    |
| `title`            | TEXT    | Required                                      |
| `author`           | TEXT    | Comma-separated if multiple; `NULL` if unknown|
| `publication_year` | INTEGER | `NULL` if unknown                             |
| `external_id`      | TEXT    | Open Library work key; `UNIQUE` prevents duplicates |

## 11. Example Output

The output below was captured from real runs of `python main.py` on
2026-12-10. The books returned depend on Open Library's live data, so your
list may differ.

**First run** (empty database):

```
Fetching up to 10 'science_fiction' books from Open Library...

No.  Title                                         Author                         Year
----------------------------------------------------------------------------------------
1    1984                                          George Orwell                  1949
2    Alice's Adventures in Wonderland              Lewis Carroll                  1865
3    Brave New World                               Aldous Huxley                  1932
4    Flatland                                      Edwin Abbott Abbott            1884
5    Frankenstein; or, The Modern Prometheus       Mary Shelley                   1818
6    The Iron Heel                                 Jack London                    1907
7    The Jewel of Seven Stars                      Bram Stoker                    1902
8    The Lost World                                Arthur Conan Doyle             1900
9    The Time Machine                              H. G. Wells                    1895
10   The Wonderful Wizard of Oz                    L. Frank Baum                  1899

Summary
-------
Records fetched from API : 10
Valid records            : 10
Skipped (invalid)        : 0
Newly inserted           : 10
Duplicates ignored       : 0
Total stored in database : 10
Database file            : ...\Project-1-Books-API-SQLite\data\books.db
```

**Second run** (same books again; duplicate prevention in action; book table
omitted here because it is identical):

```
Summary
-------
Records fetched from API : 10
Valid records            : 10
Skipped (invalid)        : 0
Newly inserted           : 0
Duplicates ignored       : 10
Total stored in database : 10
```

**No network connection** (simulated):

```
Fetching up to 10 'science_fiction' books from Open Library...

API error: Could not connect to Open Library. Check your internet connection.
```

## 12. Error Handling

| Situation                          | Where handled   | Behaviour                                   |
|------------------------------------|-----------------|---------------------------------------------|
| No internet / DNS failure          | `api_client.py` | `BookAPIError`: "Could not connect…"        |
| Server too slow                    | `api_client.py` | `BookAPIError`: "Request timed out…"        |
| HTTP 4xx / 5xx response            | `api_client.py` | `BookAPIError` with the status code         |
| Response body is not JSON          | `api_client.py` | `BookAPIError`: "…not valid JSON"           |
| JSON has no `works` list           | `api_client.py` | `BookAPIError`: "Unexpected API response…"  |
| Missing / blank title              | `api_client.py` | Record skipped and counted                  |
| Missing external identifier        | `api_client.py` | Record skipped and counted                  |
| Missing author or year             | `api_client.py` | Stored as `NULL`                            |
| Multiple authors                   | `api_client.py` | Joined into one comma-separated string      |
| Duplicate book                     | `database.py`   | Ignored via `UNIQUE` + `INSERT OR IGNORE`   |
| SQLite error (locked, corrupt, …)  | `database.py`   | Transaction rolled back, `DatabaseError`    |

`main.py` catches `BookAPIError` and `DatabaseError`, prints a short message
and exits with status code `1`. On success it exits with `0`.

**Why skip records without an identifier?** SQLite allows many `NULL` values in
a `UNIQUE` column, so a book without an identifier could be inserted again on
every run. Skipping these records keeps duplicate prevention reliable.
Open Library normally includes the `key` field for every work.

## 13. Testing

Tests never call the real API: `requests.get` is replaced with a mock, and
each database test uses a fresh temporary SQLite file.

```bash
python -m pytest -v
```

Result from the verified run:

```
collected 22 items
...
============================= 22 passed in 0.19s ==============================
```

What the tests cover:

- **JSON parsing:** valid record, multiple authors, missing author and year,
  missing or blank title, missing identifier, invalid year, empty list,
  unexpected response format.
- **API errors:** successful request (URL, parameters and timeout checked),
  timeout, connection error, HTTP 500, invalid JSON.
- **Database:** table creation is repeatable, insert and fetch, duplicate
  prevention, `NULL` author and year, SQL-injection-style title stored safely,
  full flow from API response to database.
