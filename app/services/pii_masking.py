"""Hide personal data (PII) in ticket text before it leaves our system."""

import re
from dataclasses import dataclass, field

# Arabic-Indic (٠-٩) and Persian (۰-۹) digits -> Western digits,
# so a phone written as ٠٥٥١٢٣٤٥٦٧ is still caught.
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

# Order matters: longer, more specific patterns run first,
# so an IBAN is not half-matched as a card or phone number.
_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    # Saudi IBAN: SA + 22 digits, spaces allowed.
    ("IBAN", re.compile(r"\bSA\d{2}(?:\s?\d){20}\b", re.IGNORECASE)),
    # Saudi mobile: 05XXXXXXXX, +9665XXXXXXXX or 009665XXXXXXXX.
    # Runs before CARD: 00966... is 14 digits and would look like a card.
    ("PHONE", re.compile(r"(?:\+|00)?(?:966|0)5\d{8}\b")),
    # Card: 13 to 19 digits, in groups separated by spaces or dashes.
    ("CARD", re.compile(r"\b\d(?:[ -]?\d){12,18}\b")),
    # Saudi national ID (starts with 1) or Iqama (starts with 2): 10 digits.
    ("NATIONAL_ID", re.compile(r"\b[12]\d{9}\b")),
]


@dataclass
class MaskResult:
    text: str
    # How many of each type were hidden, e.g. {"PHONE": 1}. Never the values.
    found: dict[str, int] = field(default_factory=dict)


def mask_pii(text: str) -> MaskResult:
    masked = text.translate(_DIGITS)
    found: dict[str, int] = {}

    for label, pattern in _PATTERNS:
        masked, count = pattern.subn(f"[{label}]", masked)
        if count:
            found[label] = count

    return MaskResult(text=masked, found=found)
