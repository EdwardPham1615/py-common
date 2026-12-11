"""Gender and identity documents. For nationality, use ``Country``."""

from __future__ import annotations

import re
from enum import StrEnum


class Gender(StrEnum):
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"


class IdDocument(StrEnum):
    PASSPORT = "passport"
    VIETNAM_CITIZEN_ID = "vietnam_citizen_id"


_ID_PATTERNS = {
    IdDocument.PASSPORT: "[A-Z0-9]{6,9}",
    IdDocument.VIETNAM_CITIZEN_ID: "[0-9]{12}",
}


def normalize_id_number(number: str, document: IdDocument) -> str:
    """Passport " b1234567 " -> "B1234567". A wrong number raises ValueError."""
    number = number.strip().upper()
    if not re.fullmatch(_ID_PATTERNS[document], number):
        raise ValueError(f"not a valid {document} number")
    return number
