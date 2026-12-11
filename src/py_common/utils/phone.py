"""Phone numbers. Needs the ``phone`` extra.

Store a phone number in the E.164 form: "+", the dial code, then the number, with no
spaces. "+84912345678" is the only way to write that number.
"""

from __future__ import annotations

from typing import Annotated

import phonenumbers
from pydantic import AfterValidator

from py_common.utils.country import Country


def normalize_phone(phone: str, country: Country | None = None) -> str:
    """Write a phone number in E.164: "+84 912 345 678" -> "+84912345678".

    Pass a country to also accept its local form: "0912345678" in Country.VN.
    A number that cannot exist raises ValueError.
    """
    try:
        number = phonenumbers.parse(phone, country)
    except phonenumbers.NumberParseException:
        raise ValueError("not a phone number") from None
    if not phonenumbers.is_valid_number(number):
        raise ValueError("not a phone number")
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)


def split_phone(phone: str) -> tuple[str, str]:
    """Split into dial code and number: "+84912345678" -> ("+84", "912345678")."""
    phone = normalize_phone(phone)
    dial_code = f"+{phonenumbers.parse(phone).country_code}"
    return dial_code, phone.removeprefix(dial_code)


def country_dial_code(country: Country) -> str:
    """Country.VN -> "+84". A country without one (Antarctica) raises ValueError."""
    code = phonenumbers.country_code_for_region(country)
    if code == 0:
        raise ValueError(f"no dial code for country {country}")
    return f"+{code}"


# For pydantic models: `phone: PhoneNumber`. The number must start with "+".
PhoneNumber = Annotated[str, AfterValidator(normalize_phone)]
