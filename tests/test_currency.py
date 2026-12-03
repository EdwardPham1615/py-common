"""Money in minor units."""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import BaseModel, ValidationError

from py_common.utils import CURRENCY_DECIMALS, CurrencyCode, from_minor_units, to_minor_units

# (amount, currency, the same amount in minor units)
EXAMPLES = [
    ("19.99", "USD", 1999),
    ("19.90", "USD", 1990),
    ("-0.05", "USD", -5),
    ("0.00", "USD", 0),
    ("50000", "VND", 50000),
    ("1.500", "KWD", 1500),
    ("0.0007", "UYW", 7),
]


@pytest.mark.parametrize(("amount", "currency", "minor"), EXAMPLES)
def test_to_minor_units(amount: str, currency: str, minor: int) -> None:
    assert to_minor_units(Decimal(amount), currency) == minor


@pytest.mark.parametrize(("amount", "currency", "minor"), EXAMPLES)
def test_from_minor_units(amount: str, currency: str, minor: int) -> None:
    assert str(from_minor_units(minor, currency)) == amount


@pytest.mark.parametrize("currency", CURRENCY_DECIMALS)
def test_every_currency_converts_there_and_back(currency: str) -> None:
    assert to_minor_units(from_minor_units(123456789, currency), currency) == 123456789


def test_trailing_zeros_are_not_extra_decimals() -> None:
    assert to_minor_units(Decimal("10000.00"), "VND") == 10000


@pytest.mark.parametrize(("amount", "currency"), [("19.999", "USD"), ("1.5", "VND")])
def test_too_many_decimals_are_refused_not_rounded(amount: str, currency: str) -> None:
    with pytest.raises(ValueError, match="decimals"):
        to_minor_units(Decimal(amount), currency)


@pytest.mark.parametrize("amount", ["NaN", "Infinity", "1E+999999", "100000000000001"])
def test_an_amount_out_of_range_is_refused(amount: str) -> None:
    with pytest.raises(ValueError, match="out of range"):
        to_minor_units(Decimal(amount), "USD")


def test_the_largest_amount_fits_a_bigint_column() -> None:
    assert to_minor_units(Decimal(10**14), "UYW") < 2**63


def test_an_unknown_currency_is_refused() -> None:
    with pytest.raises(ValueError, match="unknown currency"):
        to_minor_units(Decimal(1), "ABC")
    with pytest.raises(ValueError, match="unknown currency"):
        from_minor_units(1, "ABC")


def test_decimals_come_from_iso_4217() -> None:
    # Display libraries such as Babel say 0 for all four: a 100x or 1000x error in a payment.
    decimals = [CURRENCY_DECIMALS[code] for code in ("IDR", "COP", "HUF", "IQD")]
    assert decimals == [2, 2, 2, 3]


class _Payment(BaseModel):
    currency: CurrencyCode


def test_currency_code_in_a_model() -> None:
    assert _Payment(currency="vnd").currency == "VND"
    with pytest.raises(ValidationError):
        _Payment(currency="ABC")
