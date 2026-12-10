"""
Student Score Analysis - application entry point.

Workflow:
    1. Fetch student records from the local API over HTTP.
    2. Validate the records.
    3. Calculate statistics (total, average, highest, lowest).
    4. Save a bar chart to output/student_scores.png.
    5. Print a summary.

Start the API first (Terminal 1):  python api_server.py
Then run this file (Terminal 2):   python main.py
"""

import os
import sys

from api_client import API_URL, StudentAPIError, fetch_students
from data_processor import calculate_statistics, validate_students
from visualization import create_score_chart

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
CHART_PATH = os.path.join(PROJECT_DIR, "output", "student_scores.png")

LINE = "=" * 40
DIVIDER = "-" * 40


def format_score(score):
    """Show 85 as '85' and 85.5 as '85.5'."""
    return f"{score:g}"


def print_students(students):
    """Print each student's name and score."""
    print("STUDENT SCORES")
    print(DIVIDER)
    for student in students:
        print(f"{student['name']:<12}: {format_score(student['score'])}")
    print()


def print_invalid_records(invalid):
    """Print rejected records with the reason for each."""
    print("INVALID RECORDS (skipped)")
    print(DIVIDER)
    for item in invalid:
        print(f"{item['record']!r} -> {item['reason']}")
    print()


def print_summary(stats):
    """Print the calculated statistics."""
    highest_names = ", ".join(stats["highest_students"])
    lowest_names = ", ".join(stats["lowest_students"])

    print("ANALYSIS SUMMARY")
    print(DIVIDER)
    print(f"Total students : {stats['total_students']}")
    print(f"Total marks    : {format_score(stats['total_marks'])}")
    print(f"Average score  : {stats['average']:.2f}")
    print(f"Highest score  : {format_score(stats['highest_score'])} "
          f"({highest_names})")
    print(f"Lowest score   : {format_score(stats['lowest_score'])} "
          f"({lowest_names})")
    print()


def main():
    """Run the complete fetch -> validate -> analyse -> chart workflow."""
    print(LINE)
    print("       STUDENT SCORE ANALYSIS")
    print(LINE)
    print()

    # Step 1: fetch data over HTTP.
    try:
        records = fetch_students(API_URL)
    except StudentAPIError as error:
        print(f"Error: {error}")
        print(LINE)
        return 1

    print("Successfully connected to Student API.\n")

    # Step 2: validate.
    valid, invalid = validate_students(records)
    print(f"Total records fetched: {len(records)}")
    print(f"Valid records: {len(valid)}")
    print(f"Invalid records: {len(invalid)}\n")

    if invalid:
        print_invalid_records(invalid)

    # Step 3: calculate statistics.
    stats = calculate_statistics(valid)
    if stats is None:
        print("No valid student records to analyse.")
        print(LINE)
        return 1

    print_students(valid)
    print_summary(stats)

    # Step 4: create the chart.
    try:
        create_score_chart(valid, stats["average"], CHART_PATH)
    except (OSError, ValueError) as error:
        print(f"Could not create chart: {error}")
        print(LINE)
        return 1

    print("Bar chart saved:")
    print(os.path.relpath(CHART_PATH, PROJECT_DIR))
    print()
    print(LINE)
    return 0


if __name__ == "__main__":
    sys.exit(main())
