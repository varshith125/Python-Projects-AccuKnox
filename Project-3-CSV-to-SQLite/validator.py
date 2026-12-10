"""
Validation rules for user records read from a CSV file.

Each record must have:
    - name  : not empty
    - email : a reasonable email format
    - age   : a whole number from 1 to 120
    - phone : exactly 10 digits (spaces and hyphens are allowed and removed)
    - city  : not empty

Records that fail are skipped by main.py and reported with the reason
returned from validate_user().
"""

import re

# A simple FORMAT check: some characters, "@", a domain, a dot, and an
# ending of at least two letters (e.g. "rahul@example.com").
# Note: a regular expression can only check that an email LOOKS valid.
# It cannot prove that the address actually exists or receives mail.
EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

# [0-9] is used instead of \d because \d also matches non-English digits.
AGE_PATTERN = re.compile(r"[0-9]+")
PHONE_PATTERN = re.compile(r"[0-9]{10}")

MIN_AGE = 1
MAX_AGE = 120


def clean_text(value):
    """Return the value as a string without leading/trailing spaces.

    Missing values (None) become an empty string.
    """
    if value is None:
        return ""
    return str(value).strip()


def validate_age(age_text):
    """
    Convert age text to an int.

    Returns:
        (age, None) if valid, otherwise (None, reason).
    """
    if not AGE_PATTERN.fullmatch(age_text):
        return None, f"age '{age_text}' is not a positive whole number"

    age = int(age_text)
    if not MIN_AGE <= age <= MAX_AGE:
        return None, f"age {age} is outside the range {MIN_AGE}-{MAX_AGE}"
    return age, None


def validate_phone(phone_text):
    """
    Check that a phone number has exactly 10 digits.

    Spaces and hyphens are removed first, so "90000-00001" is accepted
    and stored as "9000000001". The phone is kept as text so that a
    leading zero is never lost.

    Returns:
        (phone, None) if valid, otherwise (None, reason).
    """
    digits = phone_text.replace(" ", "").replace("-", "")
    if not PHONE_PATTERN.fullmatch(digits):
        return None, f"phone '{phone_text}' must contain exactly 10 digits"
    return digits, None


def validate_user(row):
    """
    Clean and validate one CSV row.

    Args:
        row: A dictionary from csv.DictReader, e.g.
             {"name": " Rahul ", "email": "Rahul@Example.com",
              "age": "25", "phone": "9000000001", "city": "Pune"}

    Returns:
        A tuple (user, error):
        - valid row:   ({"name": ..., "email": ..., "age": 25,
                         "phone": "9000000001", "city": ...}, None)
        - invalid row: (None, "reason the row was rejected")
    """
    if not isinstance(row, dict):
        return None, "row is malformed"

    # csv.DictReader stores any values beyond the header columns under the
    # key None, e.g. a row with 6 values for a 5-column header.
    # We do not guess which value is correct, so the row is rejected.
    if row.get(None):
        return None, "row has more fields than the header"

    name = clean_text(row.get("name"))
    # Emails are stored in lowercase so "Rahul@Example.com" and
    # "rahul@example.com" are treated as the same address.
    email = clean_text(row.get("email")).lower()
    age_text = clean_text(row.get("age"))
    phone_text = clean_text(row.get("phone"))
    city = clean_text(row.get("city"))

    # Check fields in column order and report the first problem found.
    if not name:
        return None, "name is missing or empty"

    if not email:
        return None, "email is missing or empty"
    if not EMAIL_PATTERN.fullmatch(email):
        return None, f"email '{email}' has an invalid format"

    if not age_text:
        return None, "age is missing or empty"
    age, error = validate_age(age_text)
    if error:
        return None, error

    if not phone_text:
        return None, "phone is missing or empty"
    phone, error = validate_phone(phone_text)
    if error:
        return None, error

    if not city:
        return None, "city is missing or empty"

    return {"name": name, "email": email, "age": age,
            "phone": phone, "city": city}, None
