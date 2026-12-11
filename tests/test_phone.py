"""Phone numbers."""

from __future__ import annotations

import pytest
from pydantic import BaseModel, ValidationError

from py_common.utils import Country
from py_common.utils.phone import (
    PhoneNumber,
    country_dial_code,
    normalize_phone,
    split_phone,
)


@pytest.mark.parametrize("phone", ["+84912345678", "+84 912-345-678", "+84" + "0912345678"])
def test_one_number_has_one_form(phone: str) -> None:
    assert normalize_phone(phone) == "+84912345678"


def test_a_local_number_needs_its_country() -> None:
    assert normalize_phone("0912345678", Country.VN) == "+84912345678"
    with pytest.raises(ValueError, match="not a phone number"):
        normalize_phone("0912345678")


def test_the_country_does_not_override_a_dial_code() -> None:
    assert normalize_phone("+84912345678", Country.US) == "+84912345678"


@pytest.mark.parametrize("phone", ["", "abc", "+8412345", "+84 91@5678", "+84" + "84912345678"])
def test_a_number_that_cannot_exist_is_refused(phone: str) -> None:
    with pytest.raises(ValueError, match="not a phone number"):
        normalize_phone(phone)


@pytest.mark.parametrize(
    ("phone", "parts"),
    [
        ("+84 912 345 678", ("+84", "912345678")),
        ("+12015550123", ("+1", "2015550123")),
    ],
)
def test_split_phone(phone: str, parts: tuple[str, str]) -> None:
    assert split_phone(phone) == parts


def test_country_dial_code() -> None:
    assert country_dial_code(Country.VN) == "+84"
    with pytest.raises(ValueError, match="no dial code for country AQ"):
        country_dial_code(Country.AQ)


class _SignUp(BaseModel):
    phone: PhoneNumber


def test_phone_number_in_a_model() -> None:
    assert _SignUp(phone="+84 912 345 678").phone == "+84912345678"
    with pytest.raises(ValidationError):
        _SignUp(phone="0912345678")
