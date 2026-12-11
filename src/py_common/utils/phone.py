"""Splitting phone numbers. Needs the ``phone`` extra."""

from __future__ import annotations

import phonenumbers


def split_phone(phone: str) -> tuple[str, str]:
    """Split into dial code and number: "+84 912 345 678" -> ("+84", "912345678").

    The phone must start with a dial code. One that cannot exist raises ValueError.
    """
    try:
        number = phonenumbers.parse(phone)
    except phonenumbers.NumberParseException:
        raise ValueError("not a phone number") from None
    if not phonenumbers.is_valid_number(number):
        raise ValueError("not a phone number")

    dial_code = f"+{number.country_code}"
    full = phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)
    return dial_code, full.removeprefix(dial_code)
