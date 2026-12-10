"""
SQLite storage for user records.

This module is responsible for:
    1. Opening a connection to an SQLite database file.
    2. Creating the users table if it does not exist.
    3. Upgrading (migrating) an older users table that only had
       name and email columns.
    4. Inserting users with parameterized SQL (safe from SQL injection).
    5. Preventing duplicate emails with a UNIQUE constraint.
    6. Reading all stored users back.

Existing data is never deleted: each import only ADDS new users.
"""

import os
import sqlite3

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name  TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    age   INTEGER NOT NULL,
    phone TEXT NOT NULL,
    city  TEXT NOT NULL
)
"""

# Columns added after the first version of this project (which only had
# id, name and email). SQLite only allows adding a NOT NULL column if it
# has a DEFAULT value, which is used to fill in the existing rows:
#   age = 0, phone = '', city = ''  ->  means "not provided".
NEW_COLUMNS = {
    "age": "INTEGER NOT NULL DEFAULT 0",
    "phone": "TEXT NOT NULL DEFAULT ''",
    "city": "TEXT NOT NULL DEFAULT ''",
}

# "OR IGNORE" tells SQLite to skip a row whose email already exists,
# instead of raising an error. The "?" placeholders are filled in safely
# by sqlite3, so user data can never change the SQL command itself.
INSERT_USER_SQL = """
INSERT OR IGNORE INTO users (name, email, age, phone, city)
VALUES (?, ?, ?, ?, ?)
"""

SELECT_ALL_USERS_SQL = """
SELECT id, name, email, age, phone, city
FROM users
ORDER BY id
"""


class DatabaseError(Exception):
    """Raised when a database operation fails."""


def get_connection(db_path):
    """
    Open a connection to the SQLite database at db_path.

    The parent folder is created if needed. An existing database file is
    opened as-is, never replaced. The caller must close the connection.
    """
    try:
        folder = os.path.dirname(db_path)
        if folder:
            os.makedirs(folder, exist_ok=True)

        connection = sqlite3.connect(db_path)
        # Lets us read columns by name, e.g. row["email"].
        connection.row_factory = sqlite3.Row
        return connection
    except (sqlite3.Error, OSError) as error:
        raise DatabaseError(f"Could not open database: {error}") from None


def get_column_names(connection):
    """Return the column names of the users table."""
    rows = connection.execute("PRAGMA table_info(users)").fetchall()
    return [row["name"] for row in rows]


def create_table(connection):
    """
    Create the users table, or upgrade an older one.

    - New database: the full table is created.
    - Old database (only id, name, email): the missing columns are added
      with ALTER TABLE. Existing rows are kept and get the default values.
    - Up-to-date database: nothing changes.

    Returns:
        A list of the column names that were added (empty if none).
    """
    added_columns = []
    try:
        with connection:  # commits on success, rolls back on error
            connection.execute(CREATE_TABLE_SQL)

            existing_columns = get_column_names(connection)
            for column, definition in NEW_COLUMNS.items():
                if column not in existing_columns:
                    # Column names cannot be "?" parameters in SQL. This is
                    # safe because they come from NEW_COLUMNS above, never
                    # from user input.
                    connection.execute(
                        f"ALTER TABLE users ADD COLUMN {column} {definition}")
                    added_columns.append(column)
    except sqlite3.Error as error:
        raise DatabaseError(
            f"Could not create or upgrade table: {error}") from None

    return added_columns


def insert_users(connection, users):
    """
    Insert a list of users in a single transaction.

    Users whose email is already stored (or appears earlier in the same
    list) are ignored.

    Args:
        connection: An open sqlite3 connection.
        users: List of user dictionaries from validator.py.

    Returns:
        The number of new rows actually inserted.
    """
    inserted_count = 0
    try:
        # One transaction: if any error happens, none of the rows from
        # this import are saved (rollback), so the data stays consistent.
        with connection:
            for user in users:
                cursor = connection.execute(
                    INSERT_USER_SQL,
                    (user["name"], user["email"], user["age"],
                     user["phone"], user["city"]),
                )
                # rowcount is 1 if the row was inserted, 0 if ignored.
                inserted_count += cursor.rowcount
    except sqlite3.Error as error:
        raise DatabaseError(f"Could not insert users: {error}") from None

    return inserted_count


def fetch_all_users(connection):
    """Return all stored users as a list of sqlite3.Row objects."""
    try:
        return connection.execute(SELECT_ALL_USERS_SQL).fetchall()
    except sqlite3.Error as error:
        raise DatabaseError(f"Could not read users: {error}") from None
