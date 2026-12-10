"""
Tests for the Student Score Analysis project.

- Validation and statistics tests use plain Python lists.
- API client tests replace requests.get with a mock (no server needed).
- Server tests start the REAL api_server on a free local port in a
  background thread. Everything runs on 127.0.0.1, so no internet is needed.

Run from the project folder with:
    python -m pytest -v
"""

import json
import os
import sys
import threading
from contextlib import contextmanager
from unittest.mock import Mock, patch

import pytest
import requests

# Make the project folder importable.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from api_client import StudentAPIError, fetch_students  # noqa: E402
from api_server import DATA_FILE, create_server  # noqa: E402
from data_processor import (calculate_statistics,  # noqa: E402
                            validate_students)
from visualization import create_score_chart  # noqa: E402


# ---------------------------------------------------------------------------
# Sample data and helpers
# ---------------------------------------------------------------------------

SAMPLE_STUDENTS = [
    {"id": 1, "name": "Rahul", "score": 85},
    {"id": 2, "name": "Priya", "score": 92},
    {"id": 3, "name": "Arjun", "score": 75},
    {"id": 4, "name": "Sneha", "score": 88},
    {"id": 5, "name": "Kiran", "score": 70},
    {"id": 6, "name": "Ananya", "score": 95},
    {"id": 7, "name": "Vikram", "score": 68},
    {"id": 8, "name": "Meera", "score": 81},
    {"id": 9, "name": "Rohit", "score": 78},
    {"id": 10, "name": "Divya", "score": 90},
]


def mock_response(json_data=None, status_code=200, json_error=None):
    """Build a fake requests.Response object."""
    response = Mock(status_code=status_code)
    if status_code >= 400:
        response.raise_for_status.side_effect = requests.exceptions.HTTPError(
            response=response)
    else:
        response.raise_for_status.return_value = None
    if json_error:
        response.json.side_effect = json_error
    else:
        response.json.return_value = json_data
    return response


@contextmanager
def running_server(data_file):
    """Start the real API server on a free port; yield its base URL."""
    server = create_server(port=0, data_file=str(data_file))  # 0 = any port
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = server.server_address
        yield f"http://{host}:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def test_valid_records_are_accepted():
    valid, invalid = validate_students(SAMPLE_STUDENTS)
    assert len(valid) == 10
    assert invalid == []
    assert valid[0] == {"id": 1, "name": "Rahul", "score": 85}


@pytest.mark.parametrize("record", [
    {"id": 1, "score": 80},                   # name missing
    {"id": 1, "name": "", "score": 80},       # name empty
    {"id": 1, "name": "   ", "score": 80},    # name only spaces
    {"id": 1, "name": None, "score": 80},     # name null
])
def test_missing_or_empty_name_is_invalid(record):
    valid, invalid = validate_students([record])
    assert valid == []
    assert "name" in invalid[0]["reason"]


@pytest.mark.parametrize("score", ["85", None, True, [85]])
def test_non_numeric_score_is_invalid(score):
    valid, invalid = validate_students([{"name": "Asha", "score": score}])
    assert valid == []
    assert "not a number" in invalid[0]["reason"]


def test_missing_score_is_invalid():
    valid, invalid = validate_students([{"name": "Asha"}])
    assert valid == []
    assert len(invalid) == 1


@pytest.mark.parametrize("score", [-1, 101, 150.5])
def test_score_outside_range_is_invalid(score):
    valid, invalid = validate_students([{"name": "Asha", "score": score}])
    assert valid == []
    assert "outside the range" in invalid[0]["reason"]


@pytest.mark.parametrize("score", [0, 100, 72.5])
def test_boundary_and_decimal_scores_are_valid(score):
    valid, _ = validate_students([{"name": "Asha", "score": score}])
    assert valid[0]["score"] == score


def test_non_dict_record_is_invalid():
    valid, invalid = validate_students(["Rahul, 85", 42])
    assert valid == []
    assert len(invalid) == 2


def test_mixed_valid_and_invalid_records():
    records = SAMPLE_STUDENTS[:3] + [{"name": "", "score": 50},
                                     {"name": "Bad", "score": 200}]
    valid, invalid = validate_students(records)
    assert len(valid) == 3
    assert len(invalid) == 2


def test_name_whitespace_is_trimmed():
    valid, _ = validate_students([{"name": "  Asha  ", "score": 80}])
    assert valid[0]["name"] == "Asha"


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------

def test_statistics_for_sample_data():
    stats = calculate_statistics(SAMPLE_STUDENTS)
    assert stats["total_students"] == 10
    assert stats["total_marks"] == 822
    assert stats["average"] == pytest.approx(82.2)


def test_highest_score():
    stats = calculate_statistics(SAMPLE_STUDENTS)
    assert stats["highest_score"] == 95
    assert stats["highest_students"] == ["Ananya"]


def test_lowest_score():
    stats = calculate_statistics(SAMPLE_STUDENTS)
    assert stats["lowest_score"] == 68
    assert stats["lowest_students"] == ["Vikram"]


def test_tied_scores_list_all_students():
    students = [{"name": "A", "score": 90}, {"name": "B", "score": 60},
                {"name": "C", "score": 90}, {"name": "D", "score": 60}]
    stats = calculate_statistics(students)
    assert stats["highest_students"] == ["A", "C"]
    assert stats["lowest_students"] == ["B", "D"]


def test_single_student():
    stats = calculate_statistics([{"name": "Solo", "score": 77}])
    assert stats["average"] == 77
    assert stats["highest_students"] == stats["lowest_students"] == ["Solo"]


def test_empty_student_list_returns_none():
    assert calculate_statistics([]) is None


# ---------------------------------------------------------------------------
# API client (requests.get is mocked)
# ---------------------------------------------------------------------------

@patch("api_client.requests.get")
def test_fetch_students_parses_response(mock_get):
    mock_get.return_value = mock_response({"students": SAMPLE_STUDENTS})

    students = fetch_students("http://test/api/students", timeout=3)

    assert students == SAMPLE_STUDENTS
    mock_get.assert_called_once_with("http://test/api/students", timeout=3)


@patch("api_client.requests.get")
def test_fetch_students_connection_error(mock_get):
    mock_get.side_effect = requests.exceptions.ConnectionError()
    with pytest.raises(StudentAPIError, match="Is api_server.py running"):
        fetch_students()


@patch("api_client.requests.get")
def test_fetch_students_timeout(mock_get):
    mock_get.side_effect = requests.exceptions.Timeout()
    with pytest.raises(StudentAPIError, match="timed out"):
        fetch_students()


@patch("api_client.requests.get")
def test_fetch_students_http_error(mock_get):
    mock_get.return_value = mock_response(status_code=500)
    with pytest.raises(StudentAPIError, match="500"):
        fetch_students()


@patch("api_client.requests.get")
def test_fetch_students_invalid_json(mock_get):
    mock_get.return_value = mock_response(json_error=ValueError("bad"))
    with pytest.raises(StudentAPIError, match="not valid JSON"):
        fetch_students()


@pytest.mark.parametrize("bad_body", [{}, {"students": "x"}, [1, 2], None])
@patch("api_client.requests.get")
def test_fetch_students_unexpected_format(mock_get, bad_body):
    mock_get.return_value = mock_response(bad_body)
    with pytest.raises(StudentAPIError, match="Unexpected API response"):
        fetch_students()


# ---------------------------------------------------------------------------
# Chart
# ---------------------------------------------------------------------------

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def test_chart_file_is_created(tmp_path):
    chart_path = tmp_path / "output" / "student_scores.png"

    result = create_score_chart(SAMPLE_STUDENTS, 82.2, str(chart_path))

    assert result == str(chart_path)
    assert chart_path.exists()
    assert chart_path.stat().st_size > 0
    with open(chart_path, "rb") as file:
        assert file.read(8) == PNG_SIGNATURE


def test_chart_with_no_students_raises_error(tmp_path):
    with pytest.raises(ValueError):
        create_score_chart([], 0, str(tmp_path / "empty.png"))


# ---------------------------------------------------------------------------
# Real HTTP server (runs locally on a free port)
# ---------------------------------------------------------------------------

def test_server_returns_200_with_students(tmp_path):
    data_file = tmp_path / "students.json"
    data_file.write_text(json.dumps(SAMPLE_STUDENTS), encoding="utf-8")

    with running_server(data_file) as base_url:
        response = requests.get(f"{base_url}/api/students", timeout=5)

    assert response.status_code == 200
    assert response.headers["Content-Type"] == "application/json"
    assert response.json() == {"students": SAMPLE_STUDENTS}


def test_server_returns_404_for_unknown_route(tmp_path):
    data_file = tmp_path / "students.json"
    data_file.write_text("[]", encoding="utf-8")

    with running_server(data_file) as base_url:
        response = requests.get(f"{base_url}/api/unknown", timeout=5)

    assert response.status_code == 404
    assert response.json() == {"error": "Not found"}


def test_server_returns_500_for_broken_data_file(tmp_path):
    data_file = tmp_path / "students.json"
    data_file.write_text("{ this is not json", encoding="utf-8")

    with running_server(data_file) as base_url:
        response = requests.get(f"{base_url}/api/students", timeout=5)

    assert response.status_code == 500


def test_end_to_end_with_real_sample_file():
    """Serve the real data/students.json and analyse it through HTTP."""
    with running_server(DATA_FILE) as base_url:
        records = fetch_students(f"{base_url}/api/students")

    valid, invalid = validate_students(records)
    stats = calculate_statistics(valid)

    assert len(records) == 10
    assert invalid == []
    assert stats["total_marks"] == 822
    assert f"{stats['average']:.2f}" == "82.20"
    assert (stats["highest_score"], stats["highest_students"]) == \
        (95, ["Ananya"])
    assert (stats["lowest_score"], stats["lowest_students"]) == \
        (68, ["Vikram"])
