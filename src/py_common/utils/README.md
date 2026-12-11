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
in a `BIGINT` column, next to its `Currency`. Never a float. Convert only where a
payment provider sends or wants a decimal:

```python
from decimal import Decimal

from pydantic import BaseModel

from py_common.utils import (
    Currency,
    decimal_to_minor_units,
    minor_units_to_decimal,
    minor_units_to_string,
    string_to_minor_units,
)


class Callback(BaseModel):
    amount: Decimal  # not float
    currency: Currency  # "vnd" -> Currency.VND; an unknown code fails validation


decimal_to_minor_units(Decimal("19.99"), Currency.USD)  # 1999
minor_units_to_decimal(1999, Currency.USD)  # Decimal("19.99")

# For a provider that sends or wants a string:
string_to_minor_units("19.99", Currency.USD)  # 1999
minor_units_to_string(1990, Currency.USD)  # "19.90"

Currency.VND == "VND"  # True: a Currency is also its code
Currency.VND.decimals  # 0
```

- **Nothing is rounded.** `19.999` USD or `1.5` VND raises `ValueError`. Round first, and
  say how: `amount.quantize(Decimal("0.01"), ROUND_HALF_UP)`. Python's own `round()`
  turns `0.125` into `0.12`.
- **`decimals` follows ISO 4217. A payment provider may not.** Some use another number of
  decimals for IDR, ISK, CLP or UGX, so check the provider's own table before sending it
  an amount. Do not use Babel's numbers: those are for display.
- **`Currency` is every currency, not the ones you accept.** For those, use
  `Literal[Currency.VND, Currency.USD]` as the field's type.

## Countries, languages, locales

```python
from py_common.utils import Country, Language, Locale

Country("vn")  # Country.VN (ISO 3166-1, 249 countries)
Language("vi")  # Language.VI (ISO 639-1, 183 languages)

Country.VN.languages  # (Language.VI,)
Country.CH.languages  # (Language.DE, Language.FR, Language.IT), main one first
Language.VI.countries  # [Country.VN]

Locale.VI_VN == "vi-VN"  # True
Locale.VI_VN.language  # Language.VI
Locale.VI_VN.country  # Country.VN
Locale.from_language(Language.VI)  # Locale.VI_VN
```

Use `Country.languages` only to guess a new user's language, and let them change it: many
countries speak more than one. Antarctica has none.

All three work as pydantic fields and FastAPI parameters. To read the locale a client asks
for, where an unknown one is a 422:

```python
from typing import Annotated

from fastapi import FastAPI, Header

from py_common.utils import Locale

app = FastAPI()


@app.get("/")
def home(x_locale: Annotated[Locale, Header()] = Locale.EN_US) -> str:
    return x_locale.language
```

`Locale` has nine common locales. Add the one you need; keep a language's default first.

## Phone numbers

Install the `phone` extra (about 23 MB). `pydantic-extra-types`, which it includes, checks
a number and writes it in one form:

```python
from typing import Annotated

from pydantic import BaseModel
from pydantic_extra_types.phone_numbers import PhoneNumberValidator

from py_common.utils.phone import split_phone

Phone = Annotated[str, PhoneNumberValidator(number_format="E164", default_region="VN")]


class SignUp(BaseModel):
    phone: Phone  # "0912 345 678" -> "+84912345678"


split_phone("+84912345678")  # ("+84", "912345678")
```

- **Always pass `number_format="E164"`.** The default writes `tel:+84-912-345-678`.
- **`default_region` is for numbers without a dial code.** Leave it out to refuse those.
  `supported_regions=["VN"]` refuses the numbers of every other country.
- **`split_phone` is for storing the dial code and the number in two columns.** If a form
  sends them apart, join them first: `split_phone("+84" + "0912345678")` drops the 0.
- Countries that share a dial code share it here too: the Bahamas and the US are both `+1`.

## Gender and identity documents

```python
from typing import Self

from pydantic import BaseModel, model_validator

from py_common.utils import Country, Gender, IdDocument, normalize_id_number


class Guest(BaseModel):
    gender: Gender  # male, female, other
    nationality: Country  # "vn" -> Country.VN
    id_document: IdDocument  # passport, vietnam_citizen_id
    id_number: str

    @model_validator(mode="after")
    def check_id_number(self) -> Self:
        self.id_number = normalize_id_number(self.id_number, self.id_document)
        return self
```

- **Nationality is a `Country`.** For its name in the user's language, a web page has
  `Intl.DisplayNames`, which takes the same code. The other labels belong in the app.
- **`normalize_id_number` checks the shape only.** A citizen ID is 12 digits and a passport
  6 to 9 letters or digits; neither says the document is real.
- **ID numbers are personal data.** Do not log them. The error message leaves the number
  out, but a 422 response repeats to the caller what they sent.
