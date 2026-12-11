"""Currencies, and money in minor units."""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import BaseModel, ValidationError

from py_common.utils import (
    Currency,
    decimal_to_minor_units,
    minor_units_to_decimal,
    minor_units_to_string,
    string_to_minor_units,
)

# (amount, currency, the same amount in minor units)
EXAMPLES = [
    ("19.99", Currency.USD, 1999),
    ("19.90", Currency.USD, 1990),
    ("-0.05", Currency.USD, -5),
    ("0.00", Currency.USD, 0),
    ("50000", Currency.VND, 50000),
    ("1.500", Currency.KWD, 1500),
    ("0.0007", Currency.UYW, 7),
]


@pytest.mark.parametrize(("amount", "currency", "minor"), EXAMPLES)
def test_decimal_to_minor_units(amount: str, currency: Currency, minor: int) -> None:
    assert decimal_to_minor_units(Decimal(amount), currency) == minor


@pytest.mark.parametrize(("amount", "currency", "minor"), EXAMPLES)
def test_minor_units_to_decimal(amount: str, currency: Currency, minor: int) -> None:
    assert str(minor_units_to_decimal(minor, currency)) == amount


@pytest.mark.parametrize(("amount", "currency", "minor"), EXAMPLES)
def test_strings_convert_both_ways(amount: str, currency: Currency, minor: int) -> None:
    assert string_to_minor_units(amount, currency) == minor
    assert minor_units_to_string(minor, currency) == amount


@pytest.mark.parametrize("text", ["19", "19.0", "19.000", " 19.00 "])
def test_a_string_may_write_the_same_amount_in_other_ways(text: str) -> None:
    assert string_to_minor_units(text, Currency.USD) == 1900


@pytest.mark.parametrize(
    "text", ["", "abc", "1,000.00", "1_000", "1e5", "NaN", "$5", "1.", ".5", "١٢"]
)
def test_a_string_that_is_not_an_amount_is_refused(text: str) -> None:
    with pytest.raises(ValueError, match="not an amount"):
        string_to_minor_units(text, Currency.USD)


@pytest.mark.parametrize("currency", Currency)
def test_every_currency_converts_there_and_back(currency: Currency) -> None:
    amount = minor_units_to_decimal(123456789, currency)
    assert decimal_to_minor_units(amount, currency) == 123456789


def test_trailing_zeros_are_not_extra_decimals() -> None:
    assert decimal_to_minor_units(Decimal("10000.00"), Currency.VND) == 10000


@pytest.mark.parametrize(("amount", "currency"), [("19.999", Currency.USD), ("1.5", Currency.VND)])
def test_too_many_decimals_are_refused_not_rounded(amount: str, currency: Currency) -> None:
    with pytest.raises(ValueError, match="decimals"):
        decimal_to_minor_units(Decimal(amount), currency)


@pytest.mark.parametrize("amount", ["NaN", "Infinity", "1E+999999", "100000000000001"])
def test_an_amount_out_of_range_is_refused(amount: str) -> None:
    with pytest.raises(ValueError, match="out of range"):
        decimal_to_minor_units(Decimal(amount), Currency.USD)


def test_the_largest_amount_fits_a_bigint_column() -> None:
    assert decimal_to_minor_units(Decimal(10**14), Currency.UYW) < 2**63


def test_every_member_is_named_after_its_code() -> None:
    assert all(currency.name == currency.value for currency in Currency)


def test_decimals_come_from_iso_4217() -> None:
    # Display libraries such as Babel say 0 for all four.
    currencies = (Currency.IDR, Currency.COP, Currency.HUF, Currency.IQD)
    assert [currency.decimals for currency in currencies] == [2, 2, 2, 3]


def test_a_currency_is_its_code() -> None:
    assert Currency.VND == "VND"
    assert Currency("vnd") is Currency.VND
    with pytest.raises(ValueError, match="not a valid Currency"):
        Currency("ABC")


class _Payment(BaseModel):
    currency: Currency


def test_currency_in_a_model() -> None:
    payment = _Payment.model_validate_json('{"currency": "vnd"}')
    assert payment.model_dump_json() == '{"currency":"VND"}'
    with pytest.raises(ValidationError):
        _Payment.model_validate({"currency": "ABC"})
