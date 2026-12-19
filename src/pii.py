"""PII detection = column-name hints + regex patterns + checksum validation.

Only the *type* and the *match rate* are ever stored. The matched value itself
is never kept, and the raw payload is redacted before it is saved.
"""
import re
from collections import Counter

# ---------------------------------------------------------------- checksums
# Verhoeff algorithm (used by Aadhaar numbers)
_D = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
    [2, 3, 4, 0, 1, 7, 8, 9, 5, 6], [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
    [4, 0, 1, 2, 3, 9, 5, 6, 7, 8], [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
    [6, 5, 9, 8, 7, 1, 0, 4, 3, 2], [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
    [8, 7, 6, 5, 9, 3, 2, 1, 0, 4], [9, 8, 7, 6, 5, 4, 3, 2, 1, 0],
]
_P = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
    [5, 8, 0, 3, 7, 9, 6, 1, 4, 2], [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
    [9, 4, 5, 3, 1, 2, 6, 8, 7, 0], [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
    [2, 7, 9, 3, 8, 0, 6, 4, 1, 5], [7, 0, 4, 6, 9, 1, 3, 2, 5, 8],
]
_INV = [0, 4, 3, 2, 1, 5, 6, 7, 8, 9]


def verhoeff_valid(number: str) -> bool:
    if not number.isdigit():
        return False
    c = 0
    for i, ch in enumerate(reversed(number)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


def verhoeff_checksum_digit(number: str) -> str:
    """Check digit to append to `number` (used by tests to build valid Aadhaar-like values)."""
    c = 0
    for i, ch in enumerate(reversed(number)):
        c = _D[c][_P[(i + 1) % 8][int(ch)]]
    return str(_INV[c])


def luhn_valid(number: str) -> bool:
    """Luhn checksum (credit cards)."""
    if not number.isdigit():
        return False
    total = 0
    for i, ch in enumerate(reversed(number)):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


# ----------------------------------------------------------------- patterns
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
AADHAAR = re.compile(r"(?<!\d)[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}(?!\d)")
PAN = re.compile(r"(?<![A-Z0-9])[A-Z]{5}\d{4}[A-Z](?![A-Z0-9])")
CARD = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
PHONE_IN = re.compile(r"(?<!\d)(?:\+91[\s-]?|0)?[6-9]\d{9}(?!\d)")

NAME_HINTS = {
    "email", "phone", "mobile", "aadhaar", "aadhar", "pan", "dob", "birth",
    "address", "ssn", "passport", "name",
}


def name_hint(field_path: str):
    """Cheap first check: does the column NAME look sensitive? (low confidence)"""
    for token in re.split(r"[^a-z0-9]+", field_path.lower()):
        if token in NAME_HINTS:
            return token
    return None


def classify(value: str):
    """Return the PII type found in one value, or None."""
    v = value[:500]
    if EMAIL.search(v):
        return "email"
    m = AADHAAR.search(v)
    if m and verhoeff_valid(re.sub(r"[ -]", "", m.group())):
        return "aadhaar"
    if PAN.search(v):
        return "pan"
    m = CARD.search(v)
    if m:
        digits = re.sub(r"[ -]", "", m.group())
        if 13 <= len(digits) <= 19 and luhn_valid(digits):
            return "credit_card"
    if PHONE_IN.search(v):
        return "phone_in"
    return None


def detect(values, threshold=0.3, max_sample=1000):
    """Scan a sample of values. Returns (pii_type, match_rate) or (None, None)."""
    sample = [str(v) for v in values if v is not None][:max_sample]
    if not sample:
        return None, None
    counts = Counter(t for t in (classify(v) for v in sample) if t)
    if not counts:
        return None, None
    pii_type, hits = counts.most_common(1)[0]
    rate = hits / len(sample)
    if rate >= threshold:
        return pii_type, round(rate, 3)
    return None, None
