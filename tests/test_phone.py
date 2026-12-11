"""Splitting phone numbers."""

from __future__ import annotations

from typing import Annotated

import pytest
from pydantic import BaseModel
from pydantic_extra_types.phone_numbers import PhoneNumberValidator

from py_common.utils.phone import split_phone


@pytest.mark.parametrize(
    ("phone", "parts"),
    [
        ("+84912345678", ("+84", "912345678")),
        ("+84 912-345-678", ("+84", "912345678")),
        ("+84" + "0912345678", ("+84", "912345678")),
        ("+12015550123", ("+1", "2015550123")),
        ("+390612345678", ("+39", "0612345678")),  # Italy keeps the leading 0
    ],
)
def test_split_phone(phone: str, parts: tuple[str, str]) -> None:
    assert split_phone(phone) == parts


@pytest.mark.parametrize("phone", ["", "abc", "0912345678", "+8412345", "+84" + "84912345678"])
def test_a_number_that_cannot_exist_is_refused(phone: str) -> None:
    with pytest.raises(ValueError, match="not a phone number"):
        split_phone(phone)


class _SignUp(BaseModel):
    phone: Annotated[str, PhoneNumberValidator(number_format="E164", default_region="VN")]


def test_a_number_validated_by_pydantic_can_be_split() -> None:
    sign_up = _SignUp(phone="0912 345 678")
    assert sign_up.phone == "+84912345678"
    assert split_phone(sign_up.phone) == ("+84", "912345678")
