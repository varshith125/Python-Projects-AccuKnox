# Project 3 – CSV Data Import to SQLite Database

> **AccuKnox Problem Statement:** *"CSV Data Import to Database: Create a
> Python script that reads user information from a CSV file containing name
> and email fields and inserts the records into a local SQLite database."*

A command-line Python application that reads user records from a CSV file,
validates every field, and inserts the valid records into a local SQLite
database – without creating duplicate email addresses.

The project goes beyond the required `name` and `email` fields: each user also
has `age`, `phone` and `city`, and an older two-column database is upgraded
safely without losing data.

> ℹ️ **The 50 users in `data/users.csv` are fictional sample records** created
> for this assessment. All emails use `example.com` (a domain reserved for
> examples) and all phone numbers follow the test pattern `90000000NN`.
> They are not real people.

---

## Result at a Glance

| Check (verified by running the app)              | Result                                      |
|--------------------------------------------------|---------------------------------------------|
| First import into a **fresh** database           | 50 processed, **50 inserted**, 0 invalid, 0 duplicates, 50 in DB |
| Second import of the same file                   | 50 processed, **0 inserted**, 50 duplicates ignored, 50 in DB |
| Import into an **old** 2-column database (10 users) | Columns `age, phone, city` added, 10 old users kept, 50 inserted, 60 in DB |
| CSV with 10 messy rows                           | 7 invalid rows reported with line numbers, 1 duplicate ignored, 2 inserted |
| Automated tests                                  | **84 passed**                               |

Only Python's built-in `csv`, `sqlite3`, `re` and `argparse` modules are used.
`pytest` is the only external dependency (for tests).

---

## Contents

1. [Quick Start](#1-quick-start)
2. [Requirement Checklist](#2-requirement-checklist)
3. [Features](#3-features)
4. [Technology Stack](#4-technology-stack)
5. [CSV File Format](#5-csv-file-format)
6. [Database Schema](#6-database-schema)
7. [Database Migration (Old Databases)](#7-database-migration-old-databases)
8. [Application Workflow](#8-application-workflow)
9. [Project Structure](#9-project-structure)
10. [Installation](#10-installation)
11. [Running the Application](#11-running-the-application)
12. [Importing Your Own CSV File](#12-importing-your-own-csv-file)
13. [Using the `--db` Argument](#13-using-the---db-argument)
14. [Data Validation Rules](#14-data-validation-rules)
15. [Duplicate Handling](#15-duplicate-handling)
16. [Example Output](#16-example-output)
17. [Running Tests](#17-running-tests)
18. [Error Handling](#18-error-handling)
19. [Troubleshooting](#19-troubleshooting)
20. [Design Decisions](#20-design-decisions)

---

## 1. Quick Start

Requires **Python 3.9+**. Run all commands from the `Project-3-CSV-to-SQLite`
folder. Only **one terminal** is needed.

```powershell
# One-time setup
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # macOS / Linux: source .venv/bin/activate
pip install -r requirements.txt

# Import the sample CSV (data/users.csv -> data/users.db)
python main.py

# Import your own CSV file
python main.py path\to\your_users.csv

# Import into a different database file
python main.py path\to\your_users.csv --db data\my_users.db

# Run the tests
python -m pytest -v
```

---

## 2. Requirement Checklist

| Requirement                               | How it is met                                        | File           |
|-------------------------------------------|------------------------------------------------------|----------------|
| Read user information from a CSV file     | Built-in `csv.DictReader`                            | `main.py`      |
| Name and email fields (plus age, phone, city) | All five columns required and validated          | `main.py`, `validator.py` |
| Insert into a local SQLite database       | Built-in `sqlite3`, parameterized `INSERT`           | `database.py`  |
| Prevent duplicate emails                  | `UNIQUE` constraint + `INSERT OR IGNORE`             | `database.py`  |
| Upgrade an older database safely          | `PRAGMA table_info` + `ALTER TABLE ADD COLUMN`       | `database.py`  |
| Report invalid rows                       | CSV line number + reason for every skipped row       | `main.py`      |
| Custom CSV file and database              | Optional `csv_path` argument and `--db` option       | `main.py`      |
| Show what is stored                       | STORED USERS table read back from SQLite             | `main.py`      |
| Automated tests                           | 84 pytest tests using temporary files                | `tests/test_import.py` |

---

## 3. Features

- Default input `data/users.csv`, or any CSV path given on the command line.
- Optional `--db` argument to choose a different database file.
- Validates all five fields: name, email, age, phone and city.
- Accepts headers in any order, any letter case or with spaces
  (` City , NAME `); extra columns are ignored.
- Handles CSV files saved by Excel (UTF-8 with BOM).
- Trims spaces, lower-cases emails, removes spaces/hyphens from phone numbers.
- Invalid rows are skipped and reported **with their CSV line number and reason**.
- Duplicate emails are ignored – from earlier imports and within the same file.
- **Safe migration:** an old `users` table with only `name` and `email` is
  upgraded automatically; existing users are never deleted.
- Parameterized SQL queries (safe from SQL injection).
- One transaction per import; the connection is always closed.
- Exit code `0` on success, `1` on error.

---

## 4. Technology Stack

| Purpose             | Tool                                      |
|---------------------|-------------------------------------------|
| Language            | Python 3 (tested on 3.14.5, Windows 11)   |
| CSV reading         | `csv` (standard library)                  |
| Database            | `sqlite3` (standard library)              |
| Field validation    | `re` (standard library)                   |
| Command line        | `argparse` (standard library)             |
| Testing             | `pytest`                                  |

---

## 5. CSV File Format

The first line must be a header containing these five columns:

```csv
name,email,age,phone,city
Aarav Sharma,aarav.sharma@example.com,24,9000000001,Bengaluru
Ishita Verma,ishita.verma@example.com,29,9000000002,Hyderabad
```

| Column  | Description                 | Rule                                            | Example                    |
|---------|-----------------------------|-------------------------------------------------|----------------------------|
| `name`  | Full name of the user       | Required, not empty                             | `Aarav Sharma`             |
| `email` | Email address (unique key)  | Required, valid format, stored in lowercase     | `aarav.sharma@example.com` |
| `age`   | Age in years                | Required, whole number from 1 to 120            | `24`                       |
| `phone` | Phone number                | Required, exactly 10 digits (spaces/hyphens allowed) | `9000000001`          |
| `city`  | City of residence           | Required, not empty                             | `Bengaluru`                |

Other rules:

| Rule                    | Details                                                       |
|-------------------------|---------------------------------------------------------------|
| Column order            | Any order                                                     |
| Extra columns           | Allowed and ignored                                           |
| Encoding                | UTF-8 (Excel's "CSV UTF-8" format also works)                 |
| Blank lines             | Skipped                                                       |
| Commas inside a value   | Put the value in double quotes: `"Kumar, Rahul"`              |

**Sample data:** `data/users.csv` contains **50 fictional users** with 50
unique emails, from 33 Indian cities, aged 21–50, with phone numbers
`9000000001` to `9000000050`.

---

## 6. Database Schema

The database file is created automatically at `data/users.db`
(or the path given with `--db`).

```sql
CREATE TABLE IF NOT EXISTS users (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name  TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    age   INTEGER NOT NULL,
    phone TEXT NOT NULL,
    city  TEXT NOT NULL
);
```

| Column  | Type    | Notes                                                      |
|---------|---------|------------------------------------------------------------|
| `id`    | INTEGER | Generated automatically                                    |
| `name`  | TEXT    | Required                                                   |
| `email` | TEXT    | Required; `UNIQUE` – the same email cannot be stored twice |
| `age`   | INTEGER | Required; stored as a number                               |
| `phone` | TEXT    | Required; stored as **text** so a leading `0` is never lost |
| `city`  | TEXT    | Required                                                   |

---

## 7. Database Migration (Old Databases)

The first version of this project created a `users` table with only
`id`, `name` and `email`. If such a database already exists, it is
**upgraded automatically** the next time the app runs. Nothing is deleted.

### How it works (`database.create_table`)

1. `CREATE TABLE IF NOT EXISTS` – does nothing if the table already exists.
2. `PRAGMA table_info(users)` – lists the columns the table currently has.
3. For each missing column (`age`, `phone`, `city`), run:

```sql
ALTER TABLE users ADD COLUMN age   INTEGER NOT NULL DEFAULT 0;
ALTER TABLE users ADD COLUMN phone TEXT    NOT NULL DEFAULT '';
ALTER TABLE users ADD COLUMN city  TEXT    NOT NULL DEFAULT '';
```

4. The function returns the list of added columns, and `main.py` prints a
   `DATABASE UPGRADED` notice.

### What happens to old records

| Old record                       | After migration                                         |
|----------------------------------|---------------------------------------------------------|
| `1, Rahul, rahul@gmail.com`      | `1, Rahul, rahul@gmail.com, 0, '', ''`                  |

- SQLite only allows adding a `NOT NULL` column **with a default value**. The
  defaults (`0`, `''`, `''`) mean *"not provided"* and are displayed as `-`.
- Old users keep their `id`, `name` and `email` unchanged.
- Their emails stay protected by the `UNIQUE` rule, so the same email cannot
  be imported again.
- The migration runs **only once**: on later runs all columns exist and
  nothing changes. If it is interrupted, the next run adds whichever columns
  are still missing.
- The column names in the `ALTER TABLE` statement come from a fixed list in
  the code, never from user input (SQL column names cannot use `?` parameters).

### Verified on a real old database

An existing `data/users.db` with the old schema and 10 users was upgraded
(a backup was taken first). Actual output of the first run:

```
DATABASE UPGRADED
----------------------------------------
Added column(s) to the existing users table: age, phone, city
Existing records were kept. Their new fields were not provided
and are shown as '-'.

Successfully inserted       : 50
Duplicates ignored          : 0
Total users in SQLite       : 60

STORED USERS
----------------------------------------------------------------------------------
ID   Name              Email                         Age  Phone       City
1    Rahul             rahul@gmail.com               -    -           -
2    Priya             priya@gmail.com               -    -           -
...
10   Divya             divya@gmail.com               -    -           -
31   Aarav Sharma      aarav.sharma@example.com      24   9000000001  Bengaluru
...
```

Checked directly in SQLite afterwards: 60 rows, 60 distinct emails, 10 old
rows with placeholder values, 50 new rows with full data. The second run
inserted 0 and did not show the upgrade notice again.

> To start with a clean database instead, delete `data/users.db` (only if you
> no longer need the old records) and run `python main.py` again.

---

## 8. Application Workflow

```
python main.py [csv_path] [--db DB_PATH]
      │
      ├─1─► Read arguments (default: data/users.csv → data/users.db)
      ├─2─► Check the CSV file exists ─────────────► "CSV file not found"          (exit 1)
      ├─3─► Read header + rows (csv.DictReader)
      │       ├ empty file ────────────────────────► "CSV file is empty"            (exit 1)
      │       └ a required column is missing ──────► "Missing required column(s)"   (exit 1)
      ├─4─► Validate each row (validator.py)
      ├─5─► Split into valid users and invalid rows (with line numbers)
      ├─6─► Open SQLite; create the users table, or upgrade an old one
      ├─7─► Insert valid users in one transaction (INSERT OR IGNORE)
      ├─8─► Count new rows and ignored duplicates
      ├─9─► Read all stored users back, close the connection
      └─10► Print the summary and the STORED USERS table
```

| File           | Responsibility                                                              |
|----------------|-----------------------------------------------------------------------------|
| `main.py`      | Command-line arguments, reading the CSV, running the steps, printing output |
| `validator.py` | Cleaning and validating one row; returns the reason if it is invalid        |
| `database.py`  | Connecting to SQLite, creating/upgrading the table, inserting and reading   |

---

## 9. Project Structure

```
Project-3-CSV-to-SQLite/
│
├── main.py            # Entry point: read CSV, validate, import, print summary
├── validator.py       # Validation rules for name, email, age, phone, city
├── database.py        # SQLite table, migration, inserts and queries
├── requirements.txt   # pytest (everything else is built into Python)
├── README.md          # This file
├── .gitignore         # Ignores cache, virtual environment and *.db files
│
├── data/
│   ├── users.csv      # 50 fictional sample users (input)
│   └── .gitkeep       # users.db is created here when the app runs
│
└── tests/
    └── test_import.py # 84 automated tests
```

---

## 10. Installation

```powershell
cd Project-3-CSV-to-SQLite

# Create a virtual environment
python -m venv .venv

# Activate it
.\.venv\Scripts\Activate.ps1          # Windows PowerShell
source .venv/bin/activate             # macOS / Linux

# Install dependencies
pip install -r requirements.txt
```

When the environment is active, the prompt starts with `(.venv)`.

---

## 11. Running the Application

```powershell
python main.py
```

This reads `data/users.csv` and saves to `data/users.db`. Running it again is
safe: users already in the database are skipped, and nothing is deleted.

Show all options:

```powershell
python main.py --help
```

```
usage: main.py [-h] [--db DB_PATH] [csv_path]

Import users (name, email, age, phone, city) from a CSV file into a local
SQLite database.

positional arguments:
  csv_path      path to the CSV file (default: data/users.csv)

options:
  -h, --help    show this help message and exit
  --db DB_PATH  path to the SQLite database (default: data/users.db)
```

---

## 12. Importing Your Own CSV File

Pass the path of your file as the first argument:

```powershell
python main.py path\to\your_users.csv
```

The file needs the header `name,email,age,phone,city` (any order). The users
are added to `data/users.db` together with any users already there.

If the path contains spaces, put it in quotes:
`python main.py "C:\My Files\users.csv"`.

---

## 13. Using the `--db` Argument

By default, users are saved in `data/users.db`. Use `--db` to choose another
database file – for example, to keep a test import separate:

```powershell
# Sample CSV into a separate database
python main.py --db data\test_users.db

# Your own CSV into its own database
python main.py path\to\your_users.csv --db data\my_users.db
```

- If the file does not exist, it is created with the new schema.
- If it exists with the old two-column schema, it is upgraded (see
  [section 7](#7-database-migration-old-databases)).
- If it is not an SQLite database, the import stops with an error and the
  file is left unchanged.

---

## 14. Data Validation Rules

Each row is cleaned and checked by `validator.validate_user()`. Fields are
checked in column order and the **first** problem found is reported.

| Field   | Cleaning                              | Rule                               | Reason shown if invalid                        |
|---------|---------------------------------------|------------------------------------|------------------------------------------------|
| (row)   | –                                     | Not more values than the header    | `row has more fields than the header`          |
| `name`  | Trim spaces                           | Not empty                          | `name is missing or empty`                     |
| `email` | Trim spaces, lowercase                | Not empty, valid format            | `email is missing or empty` / `email '...' has an invalid format` |
| `age`   | Trim spaces                           | Digits only, 1–120                 | `age 'abc' is not a positive whole number` / `age 150 is outside the range 1-120` |
| `phone` | Trim spaces, remove spaces and hyphens | Exactly 10 digits                 | `phone '12345' must contain exactly 10 digits` |
| `city`  | Trim spaces                           | Not empty                          | `city is missing or empty`                     |

**Examples**

| Field   | Accepted                                   | Rejected                                         |
|---------|--------------------------------------------|--------------------------------------------------|
| `email` | `rahul@example.com`, `first.last+tag@sub.example.co.in` | `rahul.example.com`, `rahul@example`, `@example.com`, `ra hul@example.com` |
| `age`   | `1`, `25`, `120`                           | `0`, `121`, `-5`, `25.5`, `abc`, `25 years`      |
| `phone` | `9000000001`, `90000 00001`, `900-000-0001`, `0123456789` | `12345`, `900000000123`, `90000abcde`, `+919000000001` |

> ⚠️ The email check is a **format check only**. A regular expression can
> confirm that an email *looks* valid; it cannot prove the address exists.
> Likewise, the phone check confirms 10 digits, not that the number is real.

---

## 15. Duplicate Handling

Duplicate emails are prevented at two levels:

1. **Database rule** – the `email` column is `UNIQUE`, so SQLite itself
   refuses to store the same email twice.
2. **Insert statement** – `INSERT OR IGNORE` skips a duplicate quietly instead
   of stopping the import:

```sql
INSERT OR IGNORE INTO users (name, email, age, phone, city)
VALUES (?, ?, ?, ?, ?)
```

**Counting** – after each insert, `cursor.rowcount` is `1` if the row was
added and `0` if it was ignored:

```
Successfully inserted = sum of rowcount
Duplicates ignored    = valid records - successfully inserted
```

| Case                                                       | Result                          |
|------------------------------------------------------------|---------------------------------|
| Email already in the database (e.g. running twice)         | Ignored, counted as duplicate   |
| Same email twice in one CSV (`Asha@Example.COM`, `asha@example.com`) | First row kept, second ignored |
| Email of an old (migrated) user                            | Ignored – old record unchanged  |

**Note on IDs:** with `AUTOINCREMENT`, SQLite uses up an ID number even when
`INSERT OR IGNORE` skips a duplicate. IDs stay unique but can have gaps
(e.g. `10` followed by `31`). This is normal database behaviour; the data
itself is correct.

---

## 16. Example Output

### First run on a fresh database (actual output, verified on 2026-12-10)

```
========================================
          CSV TO SQLITE IMPORT
========================================

Reading CSV file: data\users.csv

Total CSV records processed : 50
Valid records               : 50
Invalid records skipped     : 0

Importing records into SQLite...

Successfully inserted       : 50
Duplicates ignored          : 0
Total users in SQLite       : 50

STORED USERS
----------------------------------------------------------------------------------
ID   Name              Email                         Age  Phone       City
1    Aarav Sharma      aarav.sharma@example.com      24   9000000001  Bengaluru
2    Ishita Verma      ishita.verma@example.com      29   9000000002  Hyderabad
3    Rohan Mehta       rohan.mehta@example.com       31   9000000003  Mumbai
4    Kavya Nair        kavya.nair@example.com        22   9000000004  Kochi
5    Aditya Rao        aditya.rao@example.com        35   9000000005  Chennai
...  (rows 6-47 omitted here; all 50 are printed)
48   Anaya Ghosh       anaya.ghosh@example.com       22   9000000048  Siliguri
49   Dev Kothari       dev.kothari@example.com       34   9000000049  Mumbai
50   Sara Thomas       sara.thomas@example.com       27   9000000050  Kochi

Database saved at:
...\fresh.db

========================================
            IMPORT COMPLETED
========================================
```

### Second run – duplicates ignored (actual output)

```
Total CSV records processed : 50
Valid records               : 50
Invalid records skipped     : 0

Importing records into SQLite...

Successfully inserted       : 0
Duplicates ignored          : 50
Total users in SQLite       : 50
```

### CSV with invalid and duplicate rows (actual output)

Input file (`messy_users_v2.csv`):

```csv
 Name , EMAIL ,Age,Phone,City
  Asha Rao  , Asha@Example.COM , 29 ,90000-12345, Pune
,noname@example.com,30,9000012346,Delhi
Ben Paul,ben.example.com,31,9000012347,Goa
Chris Lobo,chris@example.com,abc,9000012348,Mumbai
Dev Shah,dev@example.com,150,9000012349,Surat

Esha Roy,esha@example.com,27,12345,Kolkata
Farhan Ali,farhan@example.com,33,9000012351,
Gita Iyer,gita@example.com,26,9000012352,Chennai,extra
Hari Menon,hari@example.com,40,9000012353,Kochi
Asha Duplicate,asha@example.com,35,9000012354,Pune
```

Command: `python main.py messy_users_v2.csv --db messy_v2.db`
(file paths shortened):

```
Total CSV records processed : 10
Valid records               : 3
Invalid records skipped     : 7

INVALID RECORDS (skipped)
----------------------------------------
Line 3   : name is missing or empty
Line 4   : email 'ben.example.com' has an invalid format
Line 5   : age 'abc' is not a positive whole number
Line 6   : age 150 is outside the range 1-120
Line 8   : phone '12345' must contain exactly 10 digits
Line 9   : city is missing or empty
Line 10  : row has more fields than the header

Importing records into SQLite...

Successfully inserted       : 2
Duplicates ignored          : 1
Total users in SQLite       : 2

STORED USERS
----------------------------------------------------------------------------------
ID   Name              Email                         Age  Phone       City
1    Asha Rao          asha@example.com              29   9000012345  Pune
2    Hari Menon        hari@example.com              40   9000012353  Kochi
```

What this shows:

- Header with spaces and mixed case was accepted.
- `Asha Rao` was cleaned: spaces trimmed, email lowercased, phone
  `90000-12345` stored as `9000012345`.
- The blank line 7 was skipped, so line numbers still match the file.
- `Asha Duplicate` has the same email as `Asha Rao`, so it was ignored.

### Error: old-format CSV (actual output)

```
Error: Missing required column(s): age, city. Expected header: name,email,age,phone,city

========================================
             IMPORT FAILED
========================================
```

---

## 17. Running Tests

All tests use pytest's `tmp_path` fixture, so they create temporary CSV files
and databases. The real `data/users.db` is never changed by the tests.

```powershell
python -m pytest -v
```

Actual result:

```
collected 84 items
...
============================= 84 passed in 0.27s ==============================
```

| Group                  | What is tested                                                             |
|------------------------|----------------------------------------------------------------------------|
| Valid records          | Valid user; values cleaned (spaces, email case, phone hyphens); age stored as int; 4 valid phone formats; valid email formats; age boundaries 1 and 120 |
| Missing fields         | Each of the 5 fields empty, blank or `None` (15 cases); each field's column missing from the row (5 cases) |
| Invalid values         | 6 invalid emails; 5 non-numeric ages; 3 out-of-range ages; 5 invalid phones; too many fields; malformed row |
| CSV reading            | Sample file has 50 valid unique users; generated 50-record CSV; missing file; empty file; header only; old 2-column CSV rejected; CSV without header; header case/order/extra columns; blank lines and line numbers; Excel BOM; mixed invalid rows reported by line number |
| Database               | All 6 columns created; `create_table` safe to repeat; insert and retrieve; leading-zero phone kept; duplicates across imports and within a batch; `UNIQUE` enforced by SQLite; special characters (`O'Brien`, `Robert'); DROP TABLE users;--`); data kept between connections; non-database file not overwritten |
| Migration              | Missing columns added; old records kept with placeholders; migration runs only once; migrated DB accepts new users and blocks old emails |
| End-to-end             | First import 50 inserted / second 0 inserted and 50 duplicates; STORED USERS read from SQLite; import into an old database (52 users); mixed invalid and duplicate rows; missing file; empty file; missing headers |

---

## 18. Error Handling

| Situation                                | Handled in      | What the user sees                                  |
|------------------------------------------|-----------------|-----------------------------------------------------|
| CSV file does not exist                  | `main.py`       | `Error: CSV file not found: ...` (exit 1)           |
| CSV file is completely empty             | `main.py`       | `Error: CSV file is empty.` (exit 1)                |
| A required column is missing             | `main.py`       | `Error: Missing required column(s): ...` (exit 1)   |
| File is not UTF-8 text                   | `main.py`       | `Error: CSV file is not valid UTF-8 text.` (exit 1) |
| CSV cannot be parsed                     | `main.py`       | `Error: Could not parse CSV file: ...` (exit 1)     |
| Invalid field value                      | `validator.py`  | Row skipped, line number and reason printed         |
| Row with too many values                 | `validator.py`  | Row skipped, line number and reason printed         |
| Duplicate email                          | `database.py`   | Row ignored, counted in `Duplicates ignored`        |
| Old database schema                      | `database.py`   | Upgraded automatically, `DATABASE UPGRADED` notice  |
| Database file is not SQLite / cannot be written | `database.py` | `Error: Could not ...` (exit 1); file not overwritten |

When the CSV file cannot be read, no database file is created.

---

## 19. Troubleshooting

**`.\.venv\Scripts\Activate.ps1 is not recognized`** or **`Cannot find path`**

The terminal is in the wrong folder. Move into the project folder first:

```powershell
cd path\to\AccuKnox-Problem-Statement-1\Project-3-CSV-to-SQLite
```

**`running scripts is disabled on this system`** (Windows)

Allow local scripts once:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

or skip activation and run `.\.venv\Scripts\python.exe main.py`.

**`Missing required column(s): age, phone, city`**

The CSV uses the old two-column format. Add the `age`, `phone` and `city`
columns to the header and to every row.

**`CSV file is not valid UTF-8 text`**

In Excel, save the file using **File → Save As → CSV UTF-8 (Comma delimited)**.

**Second run shows `Successfully inserted : 0`**

This is expected – those emails are already in the database.

**Old users show `-` for age, phone and city**

They were stored before these columns existed (see
[section 7](#7-database-migration-old-databases)).

---

## 20. Design Decisions

| Decision                                          | Reason                                                                |
|---------------------------------------------------|-----------------------------------------------------------------------|
| `csv.DictReader` instead of splitting lines       | Correctly handles quoted values, commas inside quotes and blank lines |
| Normalise headers (strip + lowercase)             | Real-world files often use `Name` or `Email`                          |
| Reject rows with too many fields                  | Guessing which value belongs to which column could store wrong data   |
| Store emails in lowercase                         | `Rahul@Example.com` and `rahul@example.com` are the same mailbox in practice |
| Phone stored as `TEXT`                            | Keeps leading zeros; phone numbers are not used for arithmetic        |
| `[0-9]` instead of `\d` in patterns               | `\d` also matches non-English digit characters                        |
| Age limited to 1–120                              | Catches typos such as `0` or `250`                                    |
| `UNIQUE` + `INSERT OR IGNORE`                     | The database guarantees no duplicates; the import does not stop on one |
| Count with `cursor.rowcount`                      | Exact inserted/duplicate numbers – nothing is hardcoded               |
| `ALTER TABLE ADD COLUMN` migration                | Upgrades old databases in place; no data is copied, dropped or lost   |
| Placeholder defaults for old rows                 | SQLite requires a default for new `NOT NULL` columns; shown as `-`    |
| One transaction per import                        | The whole batch is saved, or nothing is if an error occurs            |
| Close the connection in `finally`                 | `with connection:` in sqlite3 commits/rolls back but does **not** close |
| Fictional `example.com` data                      | Avoids using any real person's personal information                   |
