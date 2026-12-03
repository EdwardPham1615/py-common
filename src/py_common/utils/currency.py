"""Money in integer minor units, with decimals from ISO 4217 (not CLDR).

Store an amount as an integer in the currency's minor unit (USD cents, VND đồng) next
to its ISO 4217 code, and convert to or from a decimal string only at the edge that
needs one -- a PSP request, a webhook, an old API field. The number of decimals comes
from ISO 4217, which banks and card networks use. CLDR, which Babel and most locale
libraries ship, describes how to *display* an amount, and it disagrees for 15 codes:
IDR, COP and HUF have 2 decimals in ISO and 0 in CLDR, IQD has 3 and 0. An amount
stored by the CLDR count is read 100x or 1000x off by a PSP.
"""

from __future__ import annotations

import re
from decimal import Decimal
from types import MappingProxyType
from typing import Annotated

from pydantic import AfterValidator, WithJsonSchema

# ISO 4217 List One as of 2026-12: every code with a minor unit. The 13 without one
# (precious metals, bond units, SDR, XSU, XUA, XTS, XXX) are left out, so an amount
# in them cannot be converted. Changing the count of an existing code is a breaking
# change for every service that has amounts stored in it; adding a code is not.
_CODES_BY_MINOR_UNIT = {
    0: "BIF CLP DJF GNF ISK JPY KMF KRW PYG RWF UGX UYI VND VUV XAF XOF XPF",
    2: (
        "AED AFN ALL AMD AOA ARS AUD AWG AZN BAM BBD BDT BMD BND BOB BOV BRL BSD BTN BWP "
        "BYN BZD CAD CDF CHE CHF CHW CNY COP COU CRC CUP CVE CZK DKK DOP DZD EGP ERN ETB "
        "EUR FJD FKP GBP GEL GHS GIP GMD GTQ GYD HKD HNL HTG HUF IDR ILS INR IRR JMD KES "
        "KGS KHR KPW KYD KZT LAK LBP LKR LRD LSL MAD MDL MGA MKD MMK MNT MOP MRU MUR MVR "
        "MWK MXN MXV MYR MZN NAD NGN NIO NOK NPR NZD PAB PEN PGK PHP PKR PLN QAR RON RSD "
        "RUB SAR SBD SCR SDG SEK SGD SHP SLE SOS SRD SSP STN SVC SYP SZL THB TJS TMT TOP "
        "TRY TTD TWD TZS UAH USD USN UYU UZS VED VES WST XAD XCD XCG YER ZAR ZMW ZWG"
    ),
    3: "BHD IQD JOD KWD LYD OMR TND",
    4: "CLF UYW",
}

ISO_4217_MINOR_UNITS: MappingProxyType[str, int] = MappingProxyType(
    {
        code: digits
        for digits, codes in sorted(_CODES_BY_MINOR_UNIT.items())
        for code in codes.split()
    }
)
"""Number of decimals per ISO 4217 code, read-only. Answers "how many decimals",
not "does this service accept the currency": keep that list in the service."""

_INT64_MIN = -(2**63)
_INT64_MAX = 2**63 - 1
# [0-9], not \d: \d also matches other scripts' digits ("١٢"), which Decimal accepts.
_PLAIN_DECIMAL = re.compile(r"-?[0-9]+(?:\.[0-9]+)?")


class UnsupportedCurrencyError(ValueError):
    """The code is not an ISO 4217 code with a minor unit."""


def minor_unit(currency: str) -> int:
    """Decimals of ``currency``: ``"usd"`` -> 2, ``"VND"`` -> 0, ``"KWD"`` -> 3.

    Case and surrounding spaces are ignored. Raises :class:`UnsupportedCurrencyError`
    for an unknown code and for one without a minor unit (``XAU``, ``XTS``).
    """
    digits = ISO_4217_MINOR_UNITS.get(currency.strip().upper())
    if digits is None:
        raise UnsupportedCurrencyError(
            f"unsupported currency {currency!r}: not an ISO 4217 code with a minor unit"
        )
    return digits


def _normalize_code(currency: str) -> str:
    minor_unit(currency)
    return currency.strip().upper()


def to_decimal_string(amount: int, currency: str) -> str:
    """Format a minor-unit amount as a decimal string, for a PSP that wants one.

    ``1999, "USD"`` -> ``"19.99"``; ``-5, "USD"`` -> ``"-0.05"``;
    ``50000, "VND"`` -> ``"50000"``; ``1500, "KWD"`` -> ``"1.500"``.
    """
    if isinstance(amount, bool) or not isinstance(amount, int):
        raise TypeError(f"amount must be an int in minor units, not {type(amount).__name__}")
    digits = minor_unit(currency)
    if digits == 0:
        return str(amount)
    whole, fraction = divmod(abs(amount), 10**digits)
    sign = "-" if amount < 0 else ""
    return f"{sign}{whole}.{fraction:0{digits}d}"


def to_minor_units(value: str | Decimal, currency: str) -> int:
    """Parse a decimal amount into minor units, exactly.

    ``"19.99", "USD"`` -> ``1999``; ``"19.9", "USD"`` -> ``1990``;
    ``"10000.00", "VND"`` -> ``10000``. More decimals than the currency has
    (``"19.999", "USD"``, ``"1.5", "VND"``) raise ``ValueError`` rather than
    being rounded. A string must be a plain decimal (no exponent, no thousands
    separator); a ``Decimal`` must be finite; a ``float`` is refused -- declare the
    field ``Decimal`` so the digits the sender wrote reach this function unchanged.
    The result must fit a ``BIGINT`` column.
    """
    digits = minor_unit(currency)
    if isinstance(value, str):
        text = value.strip()
        if not _PLAIN_DECIMAL.fullmatch(text):
            raise ValueError(f"not a plain decimal amount: {value!r}")
        amount = Decimal(text)
    elif isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError(f"not a finite amount: {value!r}")
        amount = value
    else:
        raise TypeError(f"amount must be a str or Decimal, not {type(value).__name__}")

    # Integer arithmetic on the digits: Decimal.scaleb would round to the context's
    # 28 significant digits, which is the silent rounding this function refuses.
    sign, coefficient_digits, exponent = amount.as_tuple()
    assert isinstance(exponent, int)  # finite, checked above
    coefficient = int("".join(map(str, coefficient_digits)))
    shift = exponent + digits
    if coefficient == 0:
        return 0
    if amount.adjusted() + digits > 18:
        raise ValueError(f"amount {value!r} {currency} does not fit in 64 bits")
    if shift >= 0:
        minor = coefficient * int(10**shift)  # int(): ** with an int exponent types as Any
    else:
        # A non-zero coefficient shorter than the shift always leaves a remainder;
        # deciding that without the division avoids building 10**huge for "1E-999999".
        remainder = 1
        if -shift <= len(coefficient_digits):
            minor, remainder = divmod(coefficient, int(10**-shift))
        if remainder:
            raise ValueError(
                f"amount {value!r} has more than {digits} decimals for {currency.strip().upper()}"
            )
    minor = -minor if sign else minor
    if not _INT64_MIN <= minor <= _INT64_MAX:
        raise ValueError(f"amount {value!r} {currency} does not fit in 64 bits")
    return minor


CurrencyCode = Annotated[
    str,
    AfterValidator(_normalize_code),
    WithJsonSchema(
        {"type": "string", "enum": sorted(ISO_4217_MINOR_UNITS), "minLength": 3, "maxLength": 3}
    ),
]
"""An ISO 4217 code with a minor unit, for pydantic models: ``"vnd"`` becomes ``"VND"``,
``"XAU"`` and unknown codes fail validation."""
