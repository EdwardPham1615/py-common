"""Small shared utilities: retry, IDs (nanoid, UUIDv7, snowflake), clock, circuit breaker,
money in minor units, country, language and locale codes, gender and
identity documents."""

from __future__ import annotations

from datetime import datetime

from py_common.utils.circuit_breaker import (
    AsyncCircuitBreaker,
    CircuitOpenError,
    CircuitState,
)
from py_common.utils.clock import SYSTEM_CLOCK, Clock, FixedClock, SystemClock
from py_common.utils.country import Country
from py_common.utils.currency import (
    Currency,
    decimal_to_minor_units,
    minor_units_to_decimal,
    minor_units_to_string,
    string_to_minor_units,
)
from py_common.utils.demographic import Gender, IdDocument, normalize_id_number
from py_common.utils.ids import (
    ALPHABET_ALPHA,
    ALPHABET_ALPHANUMERIC,
    ALPHABET_DEFAULT,
    ALPHABET_LOWER,
    ALPHABET_NUMERIC,
    ALPHABET_UPPER,
    ALPHABET_UPPER_NUMERIC,
    new_nanoid,
    new_uuid7,
)
from py_common.utils.language import Language
from py_common.utils.locale import Locale
from py_common.utils.retry import retry_async, standard_retry
from py_common.utils.snowflake import (
    SnowflakeGenerator,
    configure_snowflake,
    new_snowflake_id,
    snowflake_timestamp_ms,
)

__all__ = [
    "ALPHABET_ALPHA",
    "ALPHABET_ALPHANUMERIC",
    "ALPHABET_DEFAULT",
    "ALPHABET_LOWER",
    "ALPHABET_NUMERIC",
    "ALPHABET_UPPER",
    "ALPHABET_UPPER_NUMERIC",
    "SYSTEM_CLOCK",
    "AsyncCircuitBreaker",
    "CircuitOpenError",
    "CircuitState",
    "Clock",
    "Country",
    "Currency",
    "FixedClock",
    "Gender",
    "IdDocument",
    "Language",
    "Locale",
    "SnowflakeGenerator",
    "SystemClock",
    "configure_snowflake",
    "decimal_to_minor_units",
    "minor_units_to_decimal",
    "minor_units_to_string",
    "new_nanoid",
    "new_snowflake_id",
    "new_uuid7",
    "normalize_id_number",
    "retry_async",
    "snowflake_timestamp_ms",
    "standard_retry",
    "string_to_minor_units",
    "utcnow",
]


def utcnow() -> datetime:
    """Timezone-aware UTC now — alias of :meth:`SystemClock.now`."""
    return SYSTEM_CLOCK.now()
