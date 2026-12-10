# AccuKnox Problem Statement 1 – Python Projects

A collection of three Python projects completed for **AccuKnox Problem Statement 1**, covering REST API consumption, data processing and visualization, CSV validation, and local SQLite persistence.

---

## Projects Overview

| Project | Folder | Summary | Demo / Sample Artifacts |
|---|---|---|---|
| **Project 1: Book Data Collector** | [Project-1-Books-API-SQLite/](Project-1-Books-API-SQLite/) | Fetches book records from the Open Library REST API and stores them in SQLite without duplicates. | [`data/books.db`](Project-1-Books-API-SQLite/data/books.db) |
| **Project 2: Student Score Analysis** | [Project-2-Student-Score-Analysis/](Project-2-Student-Score-Analysis/) | Serves student scores via a local REST API, computes statistics, and generates a Matplotlib bar chart. | [`data/students.json`](Project-2-Student-Score-Analysis/data/students.json), [`output/student_scores.png`](Project-2-Student-Score-Analysis/output/student_scores.png) |
| **Project 3: CSV to SQLite Import** | [Project-3-CSV-to-SQLite/](Project-3-CSV-to-SQLite/) | Reads, validates, and imports user records from CSV into SQLite with duplicate prevention and schema migration. | [`data/users.csv`](Project-3-CSV-to-SQLite/data/users.csv), [`data/demo.db`](Project-3-CSV-to-SQLite/data/demo.db) |

---

## Project Details

### 1. [Project-1-Books-API-SQLite](Project-1-Books-API-SQLite/)
- **Main Functionality:**
  - Fetches up to 10 `science_fiction` books from the Open Library REST API (`GET https://openlibrary.org/subjects/science_fiction.json?limit=10`).
  - Parses and validates `title`, `author`, `publication_year`, and `external_id` (handling multiple authors and missing optional fields).
  - Stores records in `data/books.db` (`books` table) using parameterized SQL queries and prevents duplicates via `UNIQUE` + `INSERT OR IGNORE`.
  - Reads stored records back from SQLite and prints a formatted summary table.
- **Technologies Used:** Python 3, `requests`, `sqlite3` (standard library), `pytest`.
- **Documentation:** [Project 1 README](Project-1-Books-API-SQLite/README.md)

### 2. [Project-2-Student-Score-Analysis](Project-2-Student-Score-Analysis/)
- **Main Functionality:**
  - `api_server.py` exposes a local HTTP REST endpoint (`http://127.0.0.1:8000/api/students`) backed by `data/students.json`.
  - `main.py` fetches student records over HTTP, validates names and numeric scores (`0–100`), and computes total marks, average score, highest score, and lowest score.
  - Generates a bar chart with an average reference line and saves it to `output/student_scores.png`.
- **Technologies Used:** Python 3, `http.server` (standard library), `requests`, `matplotlib`, `pytest`.
- **Documentation:** [Project 2 README](Project-2-Student-Score-Analysis/README.md)

### 3. [Project-3-CSV-to-SQLite](Project-3-CSV-to-SQLite/)
- **Main Functionality:**
  - Reads user records (`name`, `email`, `age`, `phone`, `city`) from a CSV file (handles UTF-8 with BOM, flexible header casing/order, and blank lines).
  - Validates and normalizes every field, skipping and reporting invalid rows with their CSV line number and reason.
  - Inserts valid users into SQLite (`users` table) using parameterized queries and prevents duplicate emails via `UNIQUE` + `INSERT OR IGNORE`.
  - Automatically upgrades older 2-column (`name`, `email`) databases via `ALTER TABLE ADD COLUMN` without deleting existing data.
- **Technologies Used:** Python 3, `csv`, `sqlite3`, `re`, `argparse` (standard library), `pytest`.
- **Documentation:** [Project 3 README](Project-3-CSV-to-SQLite/README.md)

---

## Repository Structure

```text
Python-Projects-AccuKnox/
│
├── README.md
├── .gitignore
│
├── Project-1-Books-API-SQLite/
│   ├── api_client.py
│   ├── database.py
│   ├── main.py
│   ├── requirements.txt
│   ├── README.md
│   ├── data/
│   │   └── books.db
│   └── tests/
│       └── test_books.py
│
├── Project-2-Student-Score-Analysis/
│   ├── api_client.py
│   ├── api_server.py
│   ├── data_processor.py
│   ├── main.py
│   ├── visualization.py
│   ├── requirements.txt
│   ├── README.md
│   ├── data/
│   │   └── students.json
│   ├── output/
│   │   └── student_scores.png
│   └── tests/
│       └── test_analysis.py
│
└── Project-3-CSV-to-SQLite/
    ├── database.py
    ├── main.py
    ├── validator.py
    ├── requirements.txt
    ├── README.md
    ├── data/
    │   ├── demo.db
    │   └── users.csv
    └── tests/
        └── test_import.py
```

---

## Installation

Each project is self-contained with its own `requirements.txt`. Requires **Python 3.9+** (tested on Python 3.14.5).

Clone the repository:

```bash
git clone https://github.com/varshith125/Python-Projects-AccuKnox.git
cd Python-Projects-AccuKnox
```

Set up a virtual environment inside the project folder you want to run:

```powershell
# Windows (PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

---

## Running Each Project & Tests

### Project 1: Book Data Collector

```bash
cd Project-1-Books-API-SQLite
python main.py
python -m pytest -v
```

### Project 2: Student Score Analysis

Run the local API server in **Terminal 1**:

```bash
cd Project-2-Student-Score-Analysis
python api_server.py
```

Run the analysis and chart generator in **Terminal 2**:

```bash
cd Project-2-Student-Score-Analysis
python main.py
```

Run tests (offline, no server required):

```bash
python -m pytest -v
```

### Project 3: CSV to SQLite Import

```bash
cd Project-3-CSV-to-SQLite
python main.py
# Or specify a custom CSV and database path:
python main.py data/users.csv --db data/demo.db
python -m pytest -v
```
