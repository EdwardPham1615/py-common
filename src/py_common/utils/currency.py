"""Convert money to and from minor units.

A minor unit is the smallest unit of a currency: 1 USD = 100 cents, 1 VND = 1 đồng.
Store amounts as whole minor units (an int), so no amount is ever rounded.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator

# How many decimals each currency has, from ISO 4217.
_NO_DECIMALS = "BIF CLP DJF GNF ISK JPY KMF KRW PYG RWF UGX UYI VND VUV XAF XOF XPF"
_TWO_DECIMALS = (
    "AED AFN ALL AMD AOA ARS AUD AWG AZN BAM BBD BDT BMD BND BOB BOV BRL BSD BTN BWP "
    "BYN BZD CAD CDF CHE CHF CHW CNY COP COU CRC CUP CVE CZK DKK DOP DZD EGP ERN ETB "
    "EUR FJD FKP GBP GEL GHS GIP GMD GTQ GYD HKD HNL HTG HUF IDR ILS INR IRR JMD KES "
    "KGS KHR KPW KYD KZT LAK LBP LKR LRD LSL MAD MDL MGA MKD MMK MNT MOP MRU MUR MVR "
    "MWK MXN MXV MYR MZN NAD NGN NIO NOK NPR NZD PAB PEN PGK PHP PKR PLN QAR RON RSD "
    "RUB SAR SBD SCR SDG SEK SGD SHP SLE SOS SRD SSP STN SVC SYP SZL THB TJS TMT TOP "
    "TRY TTD TWD TZS UAH USD USN UYU UZS VED VES WST XAD XCD XCG YER ZAR ZMW ZWG"
)
_THREE_DECIMALS = "BHD IQD JOD KWD LYD OMR TND"
_FOUR_DECIMALS = "CLF UYW"

CURRENCY_DECIMALS: dict[str, int] = {
    **dict.fromkeys(_NO_DECIMALS.split(), 0),
    **dict.fromkeys(_TWO_DECIMALS.split(), 2),
    **dict.fromkeys(_THREE_DECIMALS.split(), 3),
    **dict.fromkeys(_FOUR_DECIMALS.split(), 4),
}

# Larger than any real payment, and still fits a BIGINT column in minor units.
MAX_AMOUNT = 10**14


def _check_currency(code: str) -> str:
    """Return the code in upper case. An unknown code raises ValueError."""
    code = code.upper()
    if code not in CURRENCY_DECIMALS:
        raise ValueError(f"unknown currency: {code!r}")
    return code


# For pydantic models: `currency: CurrencyCode`.
CurrencyCode = Annotated[str, AfterValidator(_check_currency)]


def to_minor_units(amount: Decimal, currency: str) -> int:
    """19.99 USD -> 1999. Too many decimals (19.999 USD) raises ValueError."""
    decimals = CURRENCY_DECIMALS[_check_currency(currency)]
    if not amount.is_finite() or abs(amount) > MAX_AMOUNT:
        raise ValueError(f"amount out of range: {amount}")
    if amount != round(amount, decimals):
        raise ValueError(f"{currency} allows {decimals} decimals, got {amount}")
    return int(amount * 10**decimals)


def from_minor_units(amount: int, currency: str) -> Decimal:
    """1990 USD cents -> Decimal("19.90")."""
    decimals = CURRENCY_DECIMALS[_check_currency(currency)]
    return Decimal(amount).scaleb(-decimals)  # moves the decimal point; "/" would drop the 0
