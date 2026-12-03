"""Small shared utilities: retry, IDs (nanoid, UUIDv7, snowflake), clock, circuit breaker,
ISO 4217 minor units."""

from __future__ import annotations

from datetime import datetime

from py_common.utils.circuit_breaker import (
    AsyncCircuitBreaker,
    CircuitOpenError,
    CircuitState,
)
from py_common.utils.clock import SYSTEM_CLOCK, Clock, FixedClock, SystemClock
from py_common.utils.currency import (
    ISO_4217_MINOR_UNITS,
    CurrencyCode,
    UnsupportedCurrencyError,
    minor_unit,
    to_decimal_string,
    to_minor_units,
)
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
    "ISO_4217_MINOR_UNITS",
    "SYSTEM_CLOCK",
    "AsyncCircuitBreaker",
    "CircuitOpenError",
    "CircuitState",
    "Clock",
    "CurrencyCode",
    "FixedClock",
    "SnowflakeGenerator",
    "SystemClock",
    "UnsupportedCurrencyError",
    "configure_snowflake",
    "minor_unit",
    "new_nanoid",
    "new_snowflake_id",
    "new_uuid7",
    "retry_async",
    "snowflake_timestamp_ms",
    "standard_retry",
    "to_decimal_string",
    "to_minor_units",
    "utcnow",
]


def utcnow() -> datetime:
    """Timezone-aware UTC now — alias of :meth:`SystemClock.now`."""
    return SYSTEM_CLOCK.now()
