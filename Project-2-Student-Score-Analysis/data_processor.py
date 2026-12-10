"""
Validation and statistics for student score records.

All numbers (total, average, highest, lowest) are calculated here from
the data received; nothing is hardcoded.
"""

MIN_SCORE = 0
MAX_SCORE = 100


def get_validation_error(record):
    """
    Check one student record.

    Returns:
        None if the record is valid, otherwise a short reason string.
    """
    if not isinstance(record, dict):
        return "record is not a JSON object"

    name = record.get("name")
    if not isinstance(name, str) or not name.strip():
        return "name is missing or empty"

    score = record.get("score")
    # bool is a subclass of int in Python (True == 1), so reject it
    # explicitly. Text such as "85" is also rejected: it must be a number.
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        return "score is missing or not a number"

    # This check also rejects NaN, because NaN comparisons are always False.
    if not MIN_SCORE <= score <= MAX_SCORE:
        return f"score {score} is outside the range {MIN_SCORE}-{MAX_SCORE}"

    return None


def validate_students(records):
    """
    Split records into valid and invalid lists.

    Returns:
        A tuple (valid, invalid):
        - valid: list of {"id", "name", "score"} dictionaries
          (names have surrounding spaces removed).
        - invalid: list of {"record", "reason"} dictionaries explaining
          why each record was rejected.
    """
    valid = []
    invalid = []

    for record in records:
        reason = get_validation_error(record)
        if reason:
            invalid.append({"record": record, "reason": reason})
        else:
            valid.append({
                "id": record.get("id"),
                "name": record["name"].strip(),
                "score": record["score"],
            })

    return valid, invalid


def calculate_statistics(students):
    """
    Calculate summary statistics for a list of VALID students.

    Returns:
        A dictionary with the statistics, or None if the list is empty
        (this avoids dividing by zero when calculating the average).
    """
    if not students:
        return None

    scores = [student["score"] for student in students]
    total_marks = sum(scores)
    total_students = len(scores)
    highest_score = max(scores)
    lowest_score = min(scores)

    return {
        "total_students": total_students,
        "total_marks": total_marks,
        "average": total_marks / total_students,
        "highest_score": highest_score,
        # Lists, so that tied students are all reported.
        "highest_students": [s["name"] for s in students
                             if s["score"] == highest_score],
        "lowest_score": lowest_score,
        "lowest_students": [s["name"] for s in students
                            if s["score"] == lowest_score],
    }
