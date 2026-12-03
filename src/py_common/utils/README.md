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

Store an amount as a whole number of the currency's smallest unit (its **minor unit**),
in a `BIGINT` column, next to the currency code. Never a float. Convert only where a
payment provider sends or wants a decimal:

```python
from decimal import Decimal

from pydantic import BaseModel

from py_common.utils import CurrencyCode, from_minor_units, to_minor_units


class Callback(BaseModel):
    amount: Decimal  # not float
    currency: CurrencyCode  # "vnd" -> "VND"; an unknown code fails validation


to_minor_units(Decimal("19.99"), "USD")  # 1999
from_minor_units(1999, "USD")  # Decimal("19.99")
```

- **Nothing is rounded.** `19.999` USD or `1.5` VND raises `ValueError`.
- **`CURRENCY_DECIMALS` follows ISO 4217**, which payment providers use. Babel follows
  CLDR, which is for display: it says 0 decimals for IDR where ISO says 2, so an amount
  converted with it is 100 times wrong.
- **The table is not the list of currencies you accept.** Keep that list in the service.

## Phone numbers, countries, languages

Use [`pydantic-extra-types`](https://github.com/pydantic/pydantic-extra-types) in the
service; py-common does not wrap it. Three surprises, measured with 2.11.1:

- The bare `PhoneNumber` type serialises as `tel:+84-912-345-678`. For `+84912345678`, use
  `PhoneNumberValidator(number_format="E164")`.
- A national number (`0912345678`) is refused unless you set `default_region="VN"`.
- `LanguageAlpha2` takes `vi` but refuses `vi-VN`.
