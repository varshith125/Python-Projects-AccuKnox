"""
Tests for the CSV to SQLite import.

Every test uses pytest's tmp_path fixture, so CSV files and databases are
created in a temporary folder. The real data/users.db is never touched.

Run from the project folder with:
    python -m pytest -v
"""

import os
import sqlite3
import sys

import pytest

# Make the project folder importable.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import (DatabaseError, create_table,  # noqa: E402
                      fetch_all_users, get_column_names, get_connection,
                      insert_users)
from main import (DEFAULT_CSV_PATH, CSVFileError, main,  # noqa: E402
                  read_users_csv, validate_rows)
from validator import validate_user  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers and fixtures
# ---------------------------------------------------------------------------

HEADER = "name,email,age,phone,city\n"

# The schema used by the first version of this project (before age,
# phone and city were added). Used to test the migration.
OLD_SCHEMA_SQL = """
CREATE TABLE users (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name  TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE
)
"""


def make_row(**changes):
    """A valid CSV row (as csv.DictReader gives it), with optional changes."""
    row = {"name": "Rahul", "email": "rahul@example.com", "age": "25",
           "phone": "9000000001", "city": "Pune"}
    row.update(changes)
    return row


def make_user(email, name="Test User", age=30, phone="9000000000",
              city="Pune"):
    """A validated user dictionary, as validator.validate_user returns it."""
    return {"name": name, "email": email, "age": age, "phone": phone,
            "city": city}


def write_csv(tmp_path, text, filename="users.csv"):
    """Write text to a temporary CSV file and return its path."""
    path = tmp_path / filename
    path.write_text(text, encoding="utf-8")
    return str(path)


def create_old_database(db_path):
    """Create a database with the OLD 3-column schema and two users."""
    conn = sqlite3.connect(db_path)
    try:
        with conn:
            conn.execute(OLD_SCHEMA_SQL)
            conn.execute("INSERT INTO users (name, email) "
                         "VALUES ('Old One', 'old1@gmail.com')")
            conn.execute("INSERT INTO users (name, email) "
                         "VALUES ('Old Two', 'old2@gmail.com')")
    finally:
        conn.close()


def count_users(db_path):
    """Count rows in the users table (opens and closes its own connection)."""
    conn = sqlite3.connect(db_path)
    try:
        return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    finally:
        conn.close()


@pytest.fixture
def connection(tmp_path):
    """An open connection to a fresh temporary database with the table."""
    conn = get_connection(str(tmp_path / "test.db"))
    create_table(conn)
    yield conn
    conn.close()


# ---------------------------------------------------------------------------
# validator.py - valid records
# ---------------------------------------------------------------------------

def test_valid_user():
    user, error = validate_user(make_row())
    assert error is None
    assert user == {"name": "Rahul", "email": "rahul@example.com",
                    "age": 25, "phone": "9000000001", "city": "Pune"}


def test_values_are_cleaned():
    row = make_row(name="  Rahul ", email=" Rahul@Example.COM ",
                   age=" 25 ", phone=" 90000-00001 ", city="  Pune ")
    user, _ = validate_user(row)
    assert user == {"name": "Rahul", "email": "rahul@example.com",
                    "age": 25, "phone": "9000000001", "city": "Pune"}


def test_age_is_stored_as_integer():
    user, _ = validate_user(make_row(age="42"))
    assert user["age"] == 42
    assert isinstance(user["age"], int)


@pytest.mark.parametrize("phone", ["9000000001", "90000 00001",
                                   "900-000-0001", "0123456789"])
def test_valid_phone_formats(phone):
    user, error = validate_user(make_row(phone=phone))
    assert error is None
    assert len(user["phone"]) == 10
    assert user["phone"].isdigit()


@pytest.mark.parametrize("email", ["first.last+tag@sub.example.co.in",
                                   "a_b-c@domain.io"])
def test_valid_email_formats(email):
    user, error = validate_user(make_row(email=email))
    assert error is None
    assert user["email"] == email


@pytest.mark.parametrize("age", ["1", "120"])
def test_age_boundaries_are_valid(age):
    _, error = validate_user(make_row(age=age))
    assert error is None


# ---------------------------------------------------------------------------
# validator.py - missing fields
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("field", ["name", "email", "age", "phone", "city"])
@pytest.mark.parametrize("bad_value", ["", "   ", None])
def test_missing_field_is_invalid(field, bad_value):
    user, error = validate_user(make_row(**{field: bad_value}))
    assert user is None
    assert error == f"{field} is missing or empty"


@pytest.mark.parametrize("field", ["name", "email", "age", "phone", "city"])
def test_missing_column_in_row_is_invalid(field):
    row = make_row()
    del row[field]
    user, error = validate_user(row)
    assert user is None
    assert error == f"{field} is missing or empty"


# ---------------------------------------------------------------------------
# validator.py - invalid values
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("email", [
    "rahul.example.com",    # no @
    "rahul@",               # no domain
    "@example.com",         # no name before @
    "rahul@example",        # no dot in domain
    "ra hul@example.com",   # space inside
    "rahul@@example.com",   # two @
])
def test_invalid_email(email):
    user, error = validate_user(make_row(email=email))
    assert user is None
    assert "invalid format" in error


@pytest.mark.parametrize("age", ["abc", "25.5", "-5", "25 years", "2 5"])
def test_age_not_a_whole_number(age):
    user, error = validate_user(make_row(age=age))
    assert user is None
    assert "not a positive whole number" in error


@pytest.mark.parametrize("age", ["0", "121", "999"])
def test_age_out_of_range(age):
    user, error = validate_user(make_row(age=age))
    assert user is None
    assert "outside the range 1-120" in error


@pytest.mark.parametrize("phone", [
    "12345",            # too short
    "900000000123",     # too long
    "90000abcde",       # letters
    "+919000000001",    # country code
    "(900)0000001",     # brackets
])
def test_invalid_phone(phone):
    user, error = validate_user(make_row(phone=phone))
    assert user is None
    assert "must contain exactly 10 digits" in error


def test_row_with_extra_fields_is_invalid():
    row = make_row()
    row[None] = ["unexpected"]   # how csv.DictReader stores extra values
    user, error = validate_user(row)
    assert user is None
    assert error == "row has more fields than the header"


def test_non_dict_row_is_invalid():
    user, error = validate_user(["Rahul", "rahul@example.com"])
    assert user is None
    assert error == "row is malformed"


# ---------------------------------------------------------------------------
# Reading CSV files (main.read_users_csv)
# ---------------------------------------------------------------------------

def test_sample_csv_has_50_valid_records():
    rows = read_users_csv(DEFAULT_CSV_PATH)
    valid, invalid = validate_rows(rows)

    assert len(rows) == 50
    assert len(valid) == 50
    assert invalid == []
    # All 50 emails are unique.
    assert len({user["email"] for user in valid}) == 50


def test_generated_csv_with_50_records(tmp_path):
    lines = [f"User {n},user{n}@example.com,{20 + n % 40},"
             f"90000000{n:02d},City {n}\n" for n in range(1, 51)]
    path = write_csv(tmp_path, HEADER + "".join(lines))

    valid, invalid = validate_rows(read_users_csv(path))
    assert len(valid) == 50
    assert invalid == []


def test_missing_csv_file(tmp_path):
    with pytest.raises(CSVFileError, match="not found"):
        read_users_csv(str(tmp_path / "does_not_exist.csv"))


def test_empty_csv_file(tmp_path):
    path = write_csv(tmp_path, "")
    with pytest.raises(CSVFileError, match="empty"):
        read_users_csv(path)


def test_header_only_csv_has_no_rows(tmp_path):
    path = write_csv(tmp_path, HEADER)
    assert read_users_csv(path) == []


def test_old_two_column_csv_is_rejected(tmp_path):
    path = write_csv(tmp_path, "name,email\nRahul,rahul@example.com\n")
    with pytest.raises(CSVFileError,
                       match="Missing required column.*age, phone, city"):
        read_users_csv(path)


def test_csv_without_header_row_is_rejected(tmp_path):
    # The first data row is read as the header, so the columns are wrong.
    path = write_csv(tmp_path, "Rahul,rahul@example.com,25,9000000001,Pune\n")
    with pytest.raises(CSVFileError, match="Missing required column"):
        read_users_csv(path)


def test_header_case_spaces_order_and_extra_columns(tmp_path):
    path = write_csv(tmp_path, " City , NAME ,Email,AGE,Phone,notes\n"
                               "Pune,Rahul,rahul@example.com,25,"
                               "9000000001,hello\n")
    user, error = validate_user(read_users_csv(path)[0][1])
    assert error is None
    assert user["city"] == "Pune"
    assert user["name"] == "Rahul"


def test_blank_lines_skipped_and_line_numbers_correct(tmp_path):
    path = write_csv(tmp_path, HEADER
                     + "A,a@example.com,20,9000000001,Pune\n"
                     + "\n"
                     + "B,b@example.com,21,9000000002,Pune\n")
    assert [line for line, _ in read_users_csv(path)] == [2, 4]


def test_excel_bom_is_handled(tmp_path):
    path = tmp_path / "excel.csv"
    path.write_bytes(b"\xef\xbb\xbf" + HEADER.encode()
                     + b"Rahul,rahul@example.com,25,9000000001,Pune\n")
    assert read_users_csv(str(path))[0][1]["name"] == "Rahul"


def test_csv_with_invalid_rows_reports_line_numbers(tmp_path):
    path = write_csv(tmp_path, HEADER
                     + "Rahul,rahul@example.com,25,9000000001,Pune\n"  # 2 ok
                     + ",x@example.com,25,9000000002,Pune\n"           # 3
                     + "Priya,priya.example.com,25,9000000003,Pune\n"  # 4
                     + "Arjun,arjun@example.com,abc,9000000004,Pune\n"  # 5
                     + "Sneha,sneha@example.com,150,9000000005,Pune\n"  # 6
                     + "Kiran,kiran@example.com,25,12345,Pune\n"       # 7
                     + "Meera,meera@example.com,25,9000000007,\n"      # 8
                     + "Rohit,rohit@example.com,25\n"                  # 9
                     + "Divya,divya@example.com,25,9000000010,Pune,x\n"  # 10
                     + "Ananya,ananya@example.com,30,9000000011,Goa\n")  # 11
    valid, invalid = validate_rows(read_users_csv(path))

    assert [user["name"] for user in valid] == ["Rahul", "Ananya"]
    assert invalid == [
        {"line": 3, "reason": "name is missing or empty"},
        {"line": 4, "reason":
            "email 'priya.example.com' has an invalid format"},
        {"line": 5, "reason": "age 'abc' is not a positive whole number"},
        {"line": 6, "reason": "age 150 is outside the range 1-120"},
        {"line": 7, "reason": "phone '12345' must contain exactly 10 digits"},
        {"line": 8, "reason": "city is missing or empty"},
        {"line": 9, "reason": "phone is missing or empty"},
        {"line": 10, "reason": "row has more fields than the header"},
    ]


# ---------------------------------------------------------------------------
# database.py - schema, insertion, duplicates
# ---------------------------------------------------------------------------

def test_new_table_has_all_columns(connection):
    assert get_column_names(connection) == [
        "id", "name", "email", "age", "phone", "city"]


def test_create_table_on_new_database_adds_no_columns(tmp_path):
    conn = get_connection(str(tmp_path / "new.db"))
    try:
        assert create_table(conn) == []
        assert create_table(conn) == []   # safe to run again
    finally:
        conn.close()


def test_insert_and_fetch_users(connection):
    users = [make_user("a@example.com", name="Asha", age=25,
                       phone="9000000001", city="Pune"),
             make_user("b@example.com", name="Ben", age=40,
                       phone="9000000002", city="Goa")]

    assert insert_users(connection, users) == 2
    rows = [tuple(row) for row in fetch_all_users(connection)]
    assert rows == [
        (1, "Asha", "a@example.com", 25, "9000000001", "Pune"),
        (2, "Ben", "b@example.com", 40, "9000000002", "Goa"),
    ]


def test_phone_with_leading_zero_is_kept(connection):
    insert_users(connection, [make_user("z@example.com", phone="0123456789")])
    assert fetch_all_users(connection)[0]["phone"] == "0123456789"


def test_duplicate_emails_across_imports(connection):
    users = [make_user("a@example.com"), make_user("b@example.com")]
    assert insert_users(connection, users) == 2
    assert insert_users(connection, users) == 0
    assert len(fetch_all_users(connection)) == 2


def test_duplicate_email_within_same_batch(connection):
    users = [make_user("a@example.com", name="First"),
             make_user("a@example.com", name="Second")]
    assert insert_users(connection, users) == 1
    assert fetch_all_users(connection)[0]["name"] == "First"


def test_unique_constraint_is_enforced_by_database(connection):
    sql = ("INSERT INTO users (name, email, age, phone, city) "
           "VALUES ('A', 'a@example.com', 20, '9000000001', 'Pune')")
    connection.execute(sql)
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(sql)


def test_special_characters_are_stored_safely(connection):
    tricky = "Robert'); DROP TABLE users;--"
    insert_users(connection, [
        make_user("obrien@example.com", name="O'Brien", city="St. John's"),
        make_user("bobby@example.com", name=tricky, city=tricky),
    ])
    rows = fetch_all_users(connection)
    assert [row["name"] for row in rows] == ["O'Brien", tricky]
    assert rows[0]["city"] == "St. John's"


def test_existing_data_is_kept_between_connections(tmp_path):
    db_path = str(tmp_path / "keep.db")
    for email in ("a@example.com", "b@example.com"):
        conn = get_connection(db_path)
        create_table(conn)
        insert_users(conn, [make_user(email)])
        conn.close()
    assert count_users(db_path) == 2


def test_non_database_file_raises_error_and_is_not_overwritten(tmp_path):
    fake_db = tmp_path / "notes.db"
    fake_db.write_text("this is not an SQLite database", encoding="utf-8")

    conn = get_connection(str(fake_db))
    try:
        with pytest.raises(DatabaseError):
            create_table(conn)
    finally:
        conn.close()

    assert fake_db.read_text(encoding="utf-8") == \
        "this is not an SQLite database"


# ---------------------------------------------------------------------------
# database.py - migration of an old (name, email only) database
# ---------------------------------------------------------------------------

def test_migration_adds_missing_columns(tmp_path):
    db_path = str(tmp_path / "old.db")
    create_old_database(db_path)

    conn = get_connection(db_path)
    try:
        added = create_table(conn)
        columns = get_column_names(conn)
    finally:
        conn.close()

    assert added == ["age", "phone", "city"]
    assert columns == ["id", "name", "email", "age", "phone", "city"]


def test_migration_keeps_old_records_with_placeholders(tmp_path):
    db_path = str(tmp_path / "old.db")
    create_old_database(db_path)

    conn = get_connection(db_path)
    try:
        create_table(conn)
        rows = [tuple(row) for row in fetch_all_users(conn)]
    finally:
        conn.close()

    assert rows == [
        (1, "Old One", "old1@gmail.com", 0, "", ""),
        (2, "Old Two", "old2@gmail.com", 0, "", ""),
    ]


def test_migration_runs_only_once(tmp_path):
    db_path = str(tmp_path / "old.db")
    create_old_database(db_path)

    conn = get_connection(db_path)
    try:
        assert create_table(conn) == ["age", "phone", "city"]
        assert create_table(conn) == []
    finally:
        conn.close()


def test_migrated_database_accepts_new_users_and_blocks_duplicates(tmp_path):
    db_path = str(tmp_path / "old.db")
    create_old_database(db_path)

    conn = get_connection(db_path)
    try:
        create_table(conn)
        inserted = insert_users(conn, [
            make_user("new@example.com", age=33, city="Delhi"),
            make_user("old1@gmail.com"),   # already in the old database
        ])
        rows = fetch_all_users(conn)
    finally:
        conn.close()

    assert inserted == 1
    assert len(rows) == 3
    assert rows[2]["city"] == "Delhi"
    assert rows[0]["name"] == "Old One"   # old record unchanged


# ---------------------------------------------------------------------------
# Full application (main.main) - end-to-end
# ---------------------------------------------------------------------------

def test_first_and_second_import_of_50_records(tmp_path, capsys):
    db_path = str(tmp_path / "users.db")

    # First import: all 50 sample users are new.
    assert main([DEFAULT_CSV_PATH, "--db", db_path]) == 0
    first = capsys.readouterr().out
    assert "Total CSV records processed : 50" in first
    assert "Invalid records skipped     : 0" in first
    assert "Successfully inserted       : 50" in first
    assert "Duplicates ignored          : 0" in first
    assert "Total users in SQLite       : 50" in first
    assert "DATABASE UPGRADED" not in first

    # Second import: same file, nothing new.
    assert main([DEFAULT_CSV_PATH, "--db", db_path]) == 0
    second = capsys.readouterr().out
    assert "Total CSV records processed : 50" in second
    assert "Successfully inserted       : 0" in second
    assert "Duplicates ignored          : 50" in second
    assert "Total users in SQLite       : 50" in second

    assert count_users(db_path) == 50


def test_stored_users_table_comes_from_sqlite(tmp_path, capsys):
    db_path = str(tmp_path / "users.db")
    main([DEFAULT_CSV_PATH, "--db", db_path])
    output = capsys.readouterr().out

    assert "STORED USERS" in output
    assert "ID   Name              Email" in output
    assert "aarav.sharma@example.com" in output
    assert "9000000050" in output


def test_import_into_old_database(tmp_path, capsys):
    db_path = str(tmp_path / "old.db")
    create_old_database(db_path)

    assert main([DEFAULT_CSV_PATH, "--db", db_path]) == 0
    output = capsys.readouterr().out

    assert "DATABASE UPGRADED" in output
    assert "age, phone, city" in output
    assert "Successfully inserted       : 50" in output
    assert "Total users in SQLite       : 52" in output
    assert count_users(db_path) == 52


def test_import_with_invalid_and_duplicate_rows(tmp_path, capsys):
    csv_path = write_csv(tmp_path, HEADER
                         + "Rahul,rahul@example.com,25,9000000001,Pune\n"
                         + "Rahul Copy,RAHUL@example.com,26,9000000002,Pune\n"
                         + ",missing@example.com,25,9000000003,Pune\n"
                         + "Bad Age,badage@example.com,0,9000000004,Pune\n"
                         + "Priya,priya@example.com,30,9000000005,Delhi\n")
    db_path = str(tmp_path / "users.db")

    assert main([csv_path, "--db", db_path]) == 0
    output = capsys.readouterr().out

    assert "Total CSV records processed : 5" in output
    assert "Valid records               : 3" in output
    assert "Invalid records skipped     : 2" in output
    assert "Line 4   : name is missing or empty" in output
    assert "Line 5   : age 0 is outside the range 1-120" in output
    assert "Successfully inserted       : 2" in output
    assert "Duplicates ignored          : 1" in output
    assert count_users(db_path) == 2


def test_main_with_missing_csv_file(tmp_path, capsys):
    exit_code = main([str(tmp_path / "nope.csv"),
                      "--db", str(tmp_path / "users.db")])
    output = capsys.readouterr().out

    assert exit_code == 1
    assert "CSV file not found" in output
    assert "IMPORT FAILED" in output
    assert not (tmp_path / "users.db").exists()


def test_main_with_empty_csv_file(tmp_path, capsys):
    csv_path = write_csv(tmp_path, "")
    assert main([csv_path, "--db", str(tmp_path / "users.db")]) == 1
    assert "CSV file is empty" in capsys.readouterr().out


def test_main_with_missing_headers(tmp_path, capsys):
    csv_path = write_csv(tmp_path, "name,email\nRahul,rahul@example.com\n")
    assert main([csv_path, "--db", str(tmp_path / "users.db")]) == 1
    assert "Missing required column(s): age, phone, city" in \
        capsys.readouterr().out
