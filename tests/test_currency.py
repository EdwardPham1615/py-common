"""ISO 4217 minor units and exact conversion between minor units and decimal strings."""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import BaseModel, ValidationError

from py_common.utils import (
    ISO_4217_MINOR_UNITS,
    CurrencyCode,
    UnsupportedCurrencyError,
    minor_unit,
    to_decimal_string,
    to_minor_units,
)

INT64_MAX = 2**63 - 1
INT64_MIN = -(2**63)


def test_the_table_is_iso_list_one_with_a_minor_unit() -> None:
    assert len(ISO_4217_MINOR_UNITS) == 165
    pinned = {
        "VND": 0,
        "JPY": 0,
        "KRW": 0,
        "USD": 2,
        "EUR": 2,
        "KWD": 3,
        "BHD": 3,
        "CLF": 4,
        "UYW": 4,
    }
    assert {code: ISO_4217_MINOR_UNITS[code] for code in pinned} == pinned
    for no_minor_unit in ("XAU", "XAG", "XDR", "XTS", "XXX"):
        assert no_minor_unit not in ISO_4217_MINOR_UNITS


def test_the_table_follows_iso_where_cldr_disagrees() -> None:
    # CLDR (Babel, golang.org/x/text) gives 0 for all of these. Stored by that count,
    # an amount reaches the PSP 100x (1000x for IQD) off.
    two_not_zero = ("AFN", "ALL", "COP", "HUF", "IDR", "IRR", "KPW")
    two_not_zero += ("LAK", "LBP", "MGA", "MMK", "SOS", "SYP", "YER")
    iso_not_cldr = dict.fromkeys(two_not_zero, 2) | {"IQD": 3}
    assert {code: ISO_4217_MINOR_UNITS[code] for code in iso_not_cldr} == iso_not_cldr


def test_the_table_is_read_only() -> None:
    with pytest.raises(TypeError):
        ISO_4217_MINOR_UNITS["VND"] = 2  # type: ignore[index]


@pytest.mark.parametrize(("code", "digits"), [("usd", 2), (" VND ", 0), ("Kwd", 3)])
def test_minor_unit_ignores_case_and_spaces(code: str, digits: int) -> None:
    assert minor_unit(code) == digits


@pytest.mark.parametrize("code", ["XAU", "XTS", "ABC", "", "US"])
def test_minor_unit_refuses_codes_without_one(code: str) -> None:
    with pytest.raises(UnsupportedCurrencyError):
        minor_unit(code)


def test_an_unsupported_currency_is_a_value_error() -> None:
    assert issubclass(UnsupportedCurrencyError, ValueError)


@pytest.mark.parametrize(
    ("amount", "code", "expected"),
    [
        (1999, "USD", "19.99"),
        (-5, "USD", "-0.05"),
        (0, "USD", "0.00"),
        (50000, "VND", "50000"),
        (-50000, "VND", "-50000"),
        (1500, "KWD", "1.500"),
        (7, "UYW", "0.0007"),
        (INT64_MAX, "USD", "92233720368547758.07"),
    ],
)
def test_to_decimal_string(amount: int, code: str, expected: str) -> None:
    assert to_decimal_string(amount, code) == expected


@pytest.mark.parametrize("amount", [True, 19.99, Decimal("1999"), "1999"])
def test_to_decimal_string_takes_only_an_int(amount: object) -> None:
    with pytest.raises(TypeError):
        to_decimal_string(amount, "USD")  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("value", "code", "expected"),
    [
        ("19.99", "USD", 1999),
        ("19.9", "USD", 1990),
        ("19", "USD", 1900),
        (" 19.99 ", "usd", 1999),
        ("-0.05", "USD", -5),
        ("-0", "USD", 0),
        ("50000", "VND", 50000),
        ("10000.00", "VND", 10000),
        ("1.500", "KWD", 1500),
        ("0.0007", "UYW", 7),
        ("92233720368547758.07", "USD", INT64_MAX),
        ("-92233720368547758.08", "USD", INT64_MIN),
        (Decimal("19.99"), "USD", 1999),
        (Decimal("1E+2"), "USD", 10000),
        (Decimal("0E-30"), "USD", 0),
    ],
)
def test_to_minor_units(value: str | Decimal, code: str, expected: int) -> None:
    assert to_minor_units(value, code) == expected


@pytest.mark.parametrize(
    ("value", "code"),
    [
        ("19.999", "USD"),
        ("1.5", "VND"),
        ("1.0001", "KWD"),
        # 31 significant digits: Decimal arithmetic at the default precision of 28
        # would round this to 100 and accept it.
        ("1.000000000000000000000000000001", "USD"),
        (Decimal("1E-999999"), "USD"),
    ],
)
def test_more_decimals_than_the_currency_has_are_refused_not_rounded(
    value: str | Decimal, code: str
) -> None:
    with pytest.raises(ValueError, match="decimals"):
        to_minor_units(value, code)


@pytest.mark.parametrize(
    "value", ["1e3", "NaN", "Infinity", "", " ", "1,5", "1.", ".5", "+1", "0x10", "١٢"]
)
def test_only_a_plain_decimal_string_is_parsed(value: str) -> None:
    with pytest.raises(ValueError, match="plain decimal"):
        to_minor_units(value, "USD")


@pytest.mark.parametrize("value", [Decimal("NaN"), Decimal("Infinity"), Decimal("-Infinity")])
def test_a_decimal_must_be_finite(value: Decimal) -> None:
    with pytest.raises(ValueError, match="finite"):
        to_minor_units(value, "USD")


@pytest.mark.parametrize("value", [19.99, 1999, True, None])
def test_floats_and_other_types_are_refused(value: object) -> None:
    with pytest.raises(TypeError):
        to_minor_units(value, "USD")  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "value",
    ["92233720368547758.08", "-92233720368547758.09", "1" + "0" * 30, Decimal("1E+999999")],
)
def test_an_amount_beyond_bigint_is_refused(value: str | Decimal) -> None:
    with pytest.raises(ValueError, match="64 bits"):
        to_minor_units(value, "USD")


def test_an_unknown_currency_is_refused_before_the_amount_is_read() -> None:
    with pytest.raises(UnsupportedCurrencyError):
        to_minor_units("1", "XAU")
    with pytest.raises(UnsupportedCurrencyError):
        to_decimal_string(1, "XAU")


@pytest.mark.parametrize("code", sorted(ISO_4217_MINOR_UNITS))
def test_every_currency_round_trips(code: str) -> None:
    digits = ISO_4217_MINOR_UNITS[code]
    for amount in (0, 1, -1, 10**digits - 1, 10**digits, 123456789, INT64_MAX, INT64_MIN):
        assert to_minor_units(to_decimal_string(amount, code), code) == amount


class _Payment(BaseModel):
    currency: CurrencyCode


def test_currency_code_normalizes_case_and_spaces() -> None:
    assert _Payment(currency=" vnd ").currency == "VND"


@pytest.mark.parametrize("code", ["XAU", "ABC", "", 704])
def test_currency_code_refuses_codes_without_a_minor_unit(code: object) -> None:
    with pytest.raises(ValidationError):
        _Payment(currency=code)


def test_currency_code_publishes_the_codes_in_the_schema() -> None:
    schema = _Payment.model_json_schema()["properties"]["currency"]
    assert schema["type"] == "string"
    assert schema["enum"] == sorted(ISO_4217_MINOR_UNITS)
