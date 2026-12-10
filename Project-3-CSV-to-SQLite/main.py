"""
CSV to SQLite Import - application entry point.

Reads user records (name, email, age, phone, city) from a CSV file,
validates them and inserts the valid ones into a local SQLite database.

Usage:
    python main.py                          # imports data/users.csv
    python main.py path\\to\\your_users.csv
    python main.py your_users.csv --db data\\other.db
"""

import argparse
import csv
import os
import sys

from database import (DatabaseError, create_table, fetch_all_users,
                      get_connection, insert_users)
from validator import validate_user

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CSV_PATH = os.path.join(PROJECT_DIR, "data", "users.csv")
DEFAULT_DB_PATH = os.path.join(PROJECT_DIR, "data", "users.db")

REQUIRED_COLUMNS = ("name", "email", "age", "phone", "city")

LINE = "=" * 40
DIVIDER = "-" * 40


class CSVFileError(Exception):
    """Raised when the CSV file cannot be used at all."""


# ---------------------------------------------------------------------------
# Step 1: read the CSV file
# ---------------------------------------------------------------------------

def read_users_csv(csv_path):
    """
    Read all data rows from a CSV file.

    Returns:
        A list of (line_number, row) tuples, where row is a dictionary
        such as {"name": "Rahul", "email": "rahul@example.com", ...} and
        line_number is the row's line in the file (the header is line 1).

    Raises:
        CSVFileError: If the file is missing, empty, unreadable, or does
            not have all the required columns.
    """
    if not os.path.isfile(csv_path):
        raise CSVFileError(f"CSV file not found: {csv_path}")

    try:
        # newline="" is recommended by the csv module docs.
        # "utf-8-sig" also handles the invisible BOM that Excel adds.
        with open(csv_path, newline="", encoding="utf-8-sig") as file:
            reader = csv.DictReader(file)

            if reader.fieldnames is None:
                raise CSVFileError("CSV file is empty.")

            # Accept headers like " Name " or "EMAIL".
            reader.fieldnames = [header.strip().lower()
                                 for header in reader.fieldnames]

            missing = [column for column in REQUIRED_COLUMNS
                       if column not in reader.fieldnames]
            if missing:
                raise CSVFileError(
                    f"Missing required column(s): {', '.join(missing)}. "
                    f"Expected header: {','.join(REQUIRED_COLUMNS)}")

            # Completely blank lines are skipped by DictReader.
            return [(reader.line_num, row) for row in reader]

    except UnicodeDecodeError:
        raise CSVFileError(
            "CSV file is not valid UTF-8 text.") from None
    except csv.Error as error:
        raise CSVFileError(f"Could not parse CSV file: {error}") from None
    except OSError as error:
        raise CSVFileError(f"Could not read CSV file: {error}") from None


# ---------------------------------------------------------------------------
# Step 2: validate the rows
# ---------------------------------------------------------------------------

def validate_rows(rows):
    """
    Split CSV rows into valid users and invalid rows.

    Returns:
        A tuple (valid_users, invalid_rows) where invalid_rows is a list
        of {"line": line_number, "reason": text} dictionaries.
    """
    valid_users = []
    invalid_rows = []

    for line_number, row in rows:
        user, reason = validate_user(row)
        if user:
            valid_users.append(user)
        else:
            invalid_rows.append({"line": line_number, "reason": reason})

    return valid_users, invalid_rows


# ---------------------------------------------------------------------------
# Step 3: save to SQLite
# ---------------------------------------------------------------------------

def save_users(users, db_path):
    """
    Create/upgrade the table, insert users and read all stored users back.

    Returns:
        A tuple (added_columns, inserted_count, stored_users).
        added_columns lists any columns added to an older database.
    """
    connection = None
    try:
        connection = get_connection(db_path)
        added_columns = create_table(connection)
        inserted_count = insert_users(connection, users)
        stored_users = fetch_all_users(connection)
    finally:
        # Always close the connection, even if an error happened.
        if connection is not None:
            connection.close()

    return added_columns, inserted_count, stored_users


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------

def display_path(path):
    """Show paths inside the project as short relative paths."""
    try:
        relative = os.path.relpath(path, PROJECT_DIR)
    except ValueError:  # e.g. a different drive on Windows
        return path
    return path if relative.startswith("..") else relative


def show_value(value):
    """Show '-' for values that were not provided (migrated old rows)."""
    if value is None or value == "" or value == 0:
        return "-"
    return str(value)


def print_banner(title):
    """Print a title between two lines of '=' characters."""
    print(LINE)
    print(f"{title:^40}".rstrip())
    print(LINE)


def print_invalid_rows(invalid_rows):
    """Print each rejected row with its CSV line number and reason."""
    print("INVALID RECORDS (skipped)")
    print(DIVIDER)
    for item in invalid_rows:
        print(f"Line {item['line']:<4}: {item['reason']}")
    print()


def print_migration_notice(added_columns):
    """Explain that an older database was upgraded."""
    print("DATABASE UPGRADED")
    print(DIVIDER)
    print(f"Added column(s) to the existing users table: "
          f"{', '.join(added_columns)}")
    print("Existing records were kept. Their new fields were not provided")
    print("and are shown as '-'.\n")


def print_stored_users(stored_users):
    """Print the users read back from SQLite as a table."""
    row_format = "{:<5}{:<18}{:<30}{:<5}{:<12}{}"

    print("STORED USERS")
    print("-" * 82)
    if not stored_users:
        print("(no users stored)")
    else:
        print(row_format.format("ID", "Name", "Email", "Age", "Phone",
                                "City"))
        for user in stored_users:
            print(row_format.format(
                user["id"], user["name"], user["email"],
                show_value(user["age"]), show_value(user["phone"]),
                show_value(user["city"])))
    print()


# ---------------------------------------------------------------------------
# Main workflow
# ---------------------------------------------------------------------------

def parse_arguments(argv=None):
    """Read the command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Import users (name, email, age, phone, city) from a "
                    "CSV file into a local SQLite database.")
    parser.add_argument(
        "csv_path", nargs="?", default=DEFAULT_CSV_PATH,
        help="path to the CSV file (default: data/users.csv)")
    parser.add_argument(
        "--db", dest="db_path", default=DEFAULT_DB_PATH,
        help="path to the SQLite database (default: data/users.db)")
    return parser.parse_args(argv)


def main(argv=None):
    """Run the import. Returns 0 on success, 1 on error."""
    args = parse_arguments(argv)
    csv_path = os.path.abspath(args.csv_path)
    db_path = os.path.abspath(args.db_path)

    print_banner("CSV TO SQLITE IMPORT")
    print()
    print(f"Reading CSV file: {display_path(csv_path)}\n")

    # Steps 1-2: read and validate.
    try:
        rows = read_users_csv(csv_path)
    except CSVFileError as error:
        print(f"Error: {error}\n")
        print_banner("IMPORT FAILED")
        return 1

    valid_users, invalid_rows = validate_rows(rows)

    print(f"Total CSV records processed : {len(rows)}")
    print(f"Valid records               : {len(valid_users)}")
    print(f"Invalid records skipped     : {len(invalid_rows)}\n")

    if invalid_rows:
        print_invalid_rows(invalid_rows)

    # Step 3: insert into SQLite.
    print("Importing records into SQLite...\n")
    try:
        added_columns, inserted_count, stored_users = save_users(
            valid_users, db_path)
    except DatabaseError as error:
        print(f"Error: {error}\n")
        print_banner("IMPORT FAILED")
        return 1

    if added_columns:
        print_migration_notice(added_columns)

    print(f"Successfully inserted       : {inserted_count}")
    print(f"Duplicates ignored          : {len(valid_users) - inserted_count}")
    print(f"Total users in SQLite       : {len(stored_users)}\n")

    print_stored_users(stored_users)

    print("Database saved at:")
    print(display_path(db_path))
    print()
    print_banner("IMPORT COMPLETED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
