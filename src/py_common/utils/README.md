# `py_common.utils`

Small dependency-free helpers: ids, clocks, retries, a circuit breaker, and money in
ISO 4217 minor units.

Part of [py-common](../../../README.md).

## Snowflake ids

`bigint` ids that grow with time, for high-volume tables where UUIDs are too wide:

```python
from py_common.config import SnowflakeSettings
from py_common.utils import configure_snowflake, new_snowflake_id

configure_snowflake(settings.snowflake.worker_id)  # once, in every entry point
row_id = new_snowflake_id()
```

41 bits of milliseconds since 2026-01-01, 10 bits of worker id, 12 of sequence. The
worker id (`SNOWFLAKE__WORKER_ID`, 0–1023) must be unique per **process** that creates
ids — the API and each worker process, not each host — and `new_snowflake_id()` raises
if nothing configured it rather than defaulting to 0, because two processes both on 0
collide months later as primary-key violations. A clock that steps backwards never
repeats an id.

**Send them to browsers as strings.** A snowflake is routinely above 2**53, and
`JSON.parse` rounds it silently.

## Money

Store an amount as an integer in the currency's **minor unit** (USD cents, VND đồng) in a
`BIGINT` column, next to its ISO 4217 code. Never a float: `0.1 + 0.2 != 0.3`, and webhook
amount checks drift. Convert to a decimal only at the edge that needs one:

```python
from decimal import Decimal

from pydantic import BaseModel

from py_common.utils import CurrencyCode, to_decimal_string, to_minor_units


class Callback(BaseModel):
    amount: Decimal  # Decimal, not float: the digits the PSP sent arrive unchanged
    currency: CurrencyCode  # "vnd" -> "VND"; XAU and unknown codes fail validation


cb = Callback.model_validate_json(body)
paid = to_minor_units(cb.amount, cb.currency)  # "19.99" USD -> 1999
psp_amount = to_decimal_string(1999, "USD")  # -> "19.99"; 1500 KWD -> "1.500"
```

- **The decimals come from ISO 4217, not CLDR.** `ISO_4217_MINOR_UNITS` is List One,
  every code that has a minor unit. CLDR, which Babel and most locale libraries ship,
  describes how to *display* an amount and disagrees for 15 codes: IDR, COP, HUF and 11
  others have 2 decimals in ISO and 0 in CLDR, IQD has 3 and 0. Stored by the CLDR count,
  the amount reaches a PSP 100× or 1000× off. Use Babel for display only.
- **Nothing is rounded.** `to_minor_units("19.999", "USD")` and `("1.5", "VND")` raise
  `ValueError`. A string must be a plain decimal (`-?[0-9]+(.[0-9]+)?`, no exponent, no
  thousands separator), a `float` raises `TypeError`, and a result outside 64 bits raises.
  Negative amounts are allowed, for refunds and differences.
- **The table answers "how many decimals", not "do we take this currency".** Keep the list
  of currencies your service accepts in the service, and refuse the rest there.
- An unknown code, or one without a minor unit (`XAU`, `XTS`), raises
  `UnsupportedCurrencyError`, a `ValueError`. Changing the decimals of a code already in
  the table is a breaking change in this library; adding a code is not.

## Phone numbers, countries, languages: use `pydantic-extra-types`

py-common does not wrap these, because
[`pydantic-extra-types`](https://github.com/pydantic/pydantic-extra-types) already does the
part that is hard to get right. Install it in the service with the extra it needs
(`phonenumbers` or `pycountry`). What to know, measured with 2.11.1:

```python
from typing import Annotated

import phonenumbers
from pydantic_extra_types.country import CountryAlpha2
from pydantic_extra_types.language_code import LanguageAlpha2
from pydantic_extra_types.phone_numbers import PhoneNumberValidator

E164Phone = Annotated[
    str | phonenumbers.PhoneNumber,
    PhoneNumberValidator(number_format="E164", default_region="VN"),
]
```

- Use `PhoneNumberValidator(number_format="E164")`, not the bare `PhoneNumber` type: that
  one serialises as `tel:+84-912-345-678` (RFC 3966). With `E164`, `"+84 912 345 678"`
  becomes `"+84912345678"`. A national number (`0912345678`) is refused unless you set
  `default_region`.
- `CountryAlpha2` takes `"vn"` and returns `"VN"`. `LanguageAlpha2` takes `"vi"` but
  refuses a locale like `"vi-VN"`, and there is no BCP 47 locale type.
- Localised country names come with `pycountry` as gettext catalogues (`iso3166-1`):
  Vietnamese gives `Mỹ`, `Việt Nam`. Babel's CLDR names differ in places (`Hoa Kỳ`), so
  pick one source per product.
- Gender values, ID document types and their translated labels are product decisions and
  stay in the service.
