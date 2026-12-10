"""
Local Student Score API, built with Python's standard library only.

Serves SIMULATED sample student records (not real examination data)
from data/students.json.

Endpoint:
    GET http://127.0.0.1:8000/api/students

Response:
    {"students": [{"id": 1, "name": "Rahul", "score": 85}, ...]}

Run with:
    python api_server.py
Stop with:
    Ctrl+C
"""

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse

# 127.0.0.1 means "this computer only": other machines on the network
# cannot reach the server.
HOST = "127.0.0.1"
PORT = 8000
STUDENTS_PATH = "/api/students"

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(PROJECT_DIR, "data", "students.json")


def load_students(data_file):
    """
    Read the list of student records from a JSON file.

    Raises:
        OSError: If the file cannot be opened.
        ValueError: If the file is not valid JSON or is not a JSON list.
            (json.JSONDecodeError is a subclass of ValueError.)
    """
    with open(data_file, encoding="utf-8") as file:
        students = json.load(file)

    if not isinstance(students, list):
        raise ValueError("students.json must contain a JSON list.")
    return students


class StudentAPIHandler(BaseHTTPRequestHandler):
    """Handles HTTP requests sent to the server."""

    def do_GET(self):
        """Respond to GET requests (called automatically by http.server)."""
        # Ignore any query string, e.g. "/api/students?x=1".
        path = urlparse(self.path).path

        if path != STUDENTS_PATH:
            self.send_json(404, {"error": "Not found"})
            return

        try:
            # The file is read on every request, so edits to students.json
            # are picked up without restarting the server.
            students = load_students(self.server.data_file)
        except (OSError, ValueError) as error:
            self.log_error("Could not load student data: %s", error)
            self.send_json(500, {"error": "Could not load student data"})
            return

        self.send_json(200, {"students": students})

    def send_json(self, status_code, payload):
        """Send a Python dictionary to the client as a JSON response."""
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def create_server(host=HOST, port=PORT, data_file=DATA_FILE):
    """
    Create (but do not start) the HTTP server.

    Passing port=0 lets the operating system choose a free port, which the
    tests use so they never clash with a server already running on 8000.
    """
    server = HTTPServer((host, port), StudentAPIHandler)
    # Store the data file path on the server so the handler can find it.
    server.data_file = data_file
    return server


def main():
    """Start the server and keep it running until Ctrl+C is pressed."""
    try:
        server = create_server()
    except OSError as error:
        print(f"Could not start server on {HOST}:{PORT}: {error}")
        print("Is another program (or another api_server.py) using it?")
        return 1

    print("Student Score API is running (serving SIMULATED sample data).")
    print(f"Endpoint : http://{HOST}:{PORT}{STUDENTS_PATH}")
    print(f"Data file: {DATA_FILE}")
    print("Press Ctrl+C to stop.\n")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
