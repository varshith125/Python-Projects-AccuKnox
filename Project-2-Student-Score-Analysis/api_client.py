"""
HTTP client for the local Student Score API.

This is the ONLY way the analysis application gets student data:
it sends a GET request and reads the JSON response. It never opens
data/students.json directly.
"""

import requests

API_URL = "http://127.0.0.1:8000/api/students"
DEFAULT_TIMEOUT_SECONDS = 5


class StudentAPIError(Exception):
    """Raised when student data cannot be fetched or understood."""


def fetch_students(url=API_URL, timeout=DEFAULT_TIMEOUT_SECONDS):
    """
    Fetch the list of student records from the API.

    Args:
        url: Full URL of the students endpoint.
        timeout: Seconds to wait for the server before giving up.

    Returns:
        The list found under the "students" key of the JSON response.

    Raises:
        StudentAPIError: If the server cannot be reached, returns an error
            status, sends invalid JSON, or sends an unexpected structure.
    """
    try:
        response = requests.get(url, timeout=timeout)
        # Raises requests.HTTPError for 4xx / 5xx status codes.
        response.raise_for_status()
    except requests.exceptions.Timeout:
        raise StudentAPIError(
            f"Request timed out after {timeout} seconds.") from None
    except requests.exceptions.ConnectionError:
        raise StudentAPIError(
            f"Could not connect to the Student API at {url}. "
            "Is api_server.py running?") from None
    except requests.exceptions.HTTPError as error:
        raise StudentAPIError(
            f"Student API returned HTTP status "
            f"{error.response.status_code}.") from None
    except requests.exceptions.RequestException as error:
        raise StudentAPIError(f"Request failed: {error}") from None

    try:
        data = response.json()
    except ValueError:
        raise StudentAPIError(
            "Student API returned a response that is not valid JSON."
        ) from None

    if not isinstance(data, dict) or not isinstance(data.get("students"),
                                                    list):
        raise StudentAPIError(
            "Unexpected API response format: 'students' list not found.")

    return data["students"]
