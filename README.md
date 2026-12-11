# py-common

Reusable platform library for FastAPI (and related) Python services: config, logging, telemetry, security, storage, HTTP helpers, runtime, persistence, cache, and shared utilities.

## Install

**Requires Python 3.14+.** The floor tracks the current stable release rather
than the oldest still receiving security fixes: a consuming service is one this
team also runs, and 3.13 left its bugfix window on 2026-10-01.

Note the name: there is an unrelated `py_common` on PyPI. Install from the Git
URL below, never `pip install py-common`.

### From a Git URL (recommended for consumers)

```bash
# uv
uv add "py-common[all] @ git+https://github.com/EdwardPham1615/py-common.git@v0.4.2"

# pip
pip install "py-common[all] @ git+https://github.com/EdwardPham1615/py-common.git@v0.4.2"
```

Pin a tag or commit SHA for reproducible builds.

### Local editable (monorepo co-development)

```toml
# in your service pyproject.toml
dependencies = ["py-common[all]"]

[tool.uv.sources]
py-common = { path = "../py-common", editable = true }
```

### Optional extras

Core always installs: `pydantic`, `pydantic-settings`, `structlog`, `ecs-logging`, `opentelemetry-api`, `anyio`, `tenacity`.

| Extra | Pulls in |
|-------|----------|
| `http` | FastAPI / Starlette / httpx (Problem Details, pagination, health, middleware, client factory) |
| `storage` | aioboto3 (S3-compatible object storage) |
| `security` | FastAPI + httpx + PyJWT (Keycloak JWT / RBAC, service tokens) |
| `telemetry` | OpenTelemetry SDK + exporters + instrumentors |
| `grpc` | grpcio + OTel gRPC instrumentation |
| `runtime` | FastAPI + uvicorn + multipart + grpcio |
| `persistence` | SQLAlchemy asyncio |
| `migrations` | Alembic (thin helpers; versions stay in the service) |
| `cache` | redis (client factory, distributed lock, rate limiting) |
| `phone` | phonenumbers, pydantic-extra-types (`py_common.utils.phone`) |
| `profiling` | fastapi_profiler / pyinstrument (opt-in request profiler) |
| `worker` | Celery + kombu (≥ 5.7.0) + the `cache` and `telemetry` extras: app factory, async tasks, dead letters, schedule locks |
| `all` | Everything above |
| `dev` | ruff, mypy, pytest, pre-commit, aiosqlite, fakeredis |

Example: `uv add "py-common[http,persistence,runtime] @ git+https://github.com/EdwardPham1615/py-common.git@v0.4.2"`

## Modules

Each module has a README of its own with the details: what it does, how to configure it,
and the failure modes its design avoids.

| Module | Responsibility |
|--------|----------------|
| [`config`](src/py_common/config/README.md) | `BaseAppSettings`, nested DB/Redis/Keycloak/OTel/S3/`ProfilerSettings` (via `POSTGRES__HOST`-style env keys) |
| [`logging`](src/py_common/logging/README.md) | ECS JSON via `structlog` + `ecs-logging` + OTel correlation |
| [`telemetry`](src/py_common/telemetry/README.md) | OpenTelemetry bootstrap (traces + metrics) + instrumentors + shutdown/flush + opt-in `enable_profiler` |
| [`errors`](src/py_common/errors/README.md) | `ErrorCode` + `AppError` factories → RFC 9457 Problem Details with `type` URI + `error_code` |
| [`security`](src/py_common/security/README.md) | Keycloak JWT/JWKS validation, `Auth` deps + router factories, composable authorization requirements, `client_credentials` token provider |
| [`storage`](src/py_common/storage/README.md) | S3-compatible `ObjectStorageClient` (`aioboto3`, long-lived client) |
| [`http`](src/py_common/http/README.md) | Problem Details + handlers + `/problems` docs, `ApiResponse` envelope, pagination, health, httpx client |
| [`http.middleware`](src/py_common/http/middleware/README.md) | Request-ID/trace context, security headers, access log, RED metrics, `apply_standard_middleware`, rate-limit dependency |
| [`cache`](src/py_common/cache/README.md) | Redis factory, value cache (`Cache` / `@cached`, stampede-protected), distributed lock (auto-extend), fixed- and sliding-window rate limiters |
| [`runtime`](src/py_common/runtime/README.md) | FastAPI shell, lifespan composer, gRPC server + client channel pool (request-id interceptors), uvicorn runner |
| [`persistence`](src/py_common/persistence/README.md) | Engine/sessionmaker, structured query logging, `Base` + naming convention, Alembic helpers, `Repository` / `UnitOfWork` |
| [`utils`](src/py_common/utils/README.md) | `retry_async` (tenacity), `new_nanoid` / `new_uuid7` / snowflake ids, `Clock` / `FixedClock`, `AsyncCircuitBreaker`, money (`Currency`, `decimal_to_minor_units`, `minor_units_to_decimal`), `Country` / `Language` / `Locale`, `Gender`, `IdDocument`, `split_phone` |
| [`worker`](src/py_common/worker/README.md) | Celery app wired to settings, logging and tracing; `async def` tasks on one event loop per process; dead letters; schedule locks |
| [`testing`](src/py_common/testing/README.md) | `FakeUnitOfWork`, `InMemoryRepository`, JWT test-token factory, `assert_routes_protected` |

## Libraries we deliberately don't vendor

Both belong at the **service layer**, not here. Adding either to py-common would push its opinions onto every service at once.

**fastapi-guard** — a full security suite that would conflict with our middleware stack (CORS, headers, auth). Services needing IP ban / geo-block / bot detection can add it themselves, or better: enforce those at the API gateway. Business rate limiting lives in `py_common.cache` + `build_rate_limit_dep`.

**fastapi-redis-sdk** (official Redis SDK) — offers HTTP response caching with ETag/304, which py-common does not. Worth adding to a service that needs it, but not to py-common, because:

- it is FastAPI-coupled (`FastAPIRedis(app).lifespan()`, everything via `Depends()`, cache keys derived from `Request`), while `py_common.cache` must also work from gRPC servicers, Celery workers and CLI jobs
- its `.lifespan()` overlaps `build_lifespan`, and its flat `REDIS_*` env keys conflict with `BaseAppSettings`' nested `REDIS__URL`
- its 429 is not problem+json, which would reopen the error-contract inconsistency this library just fixed
- it has no distributed lock, so it does not replace `redis_lock` either
- it requires Redis 7.4+ and is pre-1.0

Ideas worth borrowing from it are already implemented here: fail-open limiting with a `degraded` flag, the rate DSL, and `X-RateLimit-*` headers.

## Quick usage

```python
from py_common.config import BaseAppSettings, DatabaseSettings, ProfilerSettings
from py_common.http import (
    build_health_router,
    build_problem_types_router,
    register_exception_handlers,
)
from py_common.http.middleware import apply_standard_middleware
from py_common.logging import setup_logging
from py_common.persistence import (
    create_engine_and_sessionmaker,
    database_lifespan_resource,
    migration_lifespan_resource,
)
from py_common.runtime import build_lifespan, create_base_app, run_uvicorn
from py_common.telemetry import enable_profiler


class Settings(BaseAppSettings):
    app_name: str = "my-service"
    postgres: DatabaseSettings = DatabaseSettings()
    profiler: ProfilerSettings = ProfilerSettings()


settings = Settings()
setup_logging(
    level=settings.log_level,
    service_name=settings.app_name,
    environment=settings.environment.value,
)

engine, session_factory = create_engine_and_sessionmaker(settings.postgres)

app = create_base_app(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=build_lifespan(
        [
            migration_lifespan_resource(settings.postgres),  # no-op unless auto_migrate=True
            database_lifespan_resource(engine),
        ]
    ),
    is_dev=settings.is_dev,
)
register_exception_handlers(app, problem_type_base_url=settings.http.problem_type_base_url)
apply_standard_middleware(app, settings)
enable_profiler(app, settings.profiler, environment=settings.environment.value)
app.include_router(build_health_router([]))
app.include_router(
    build_problem_types_router(problem_type_base_url=settings.http.problem_type_base_url)
)

if __name__ == "__main__":
    run_uvicorn("main:app", reload=True)
```

Raise application errors with shared `ErrorCode` values (HTTP status is fixed per code):

```python
from py_common.errors import AppError

raise AppError.input("Order 42 does not exist")
# → application/problem+json with type=/problems/input, error_code=3, status=400
```

## Governance

This library is shared by multiple services, so a change here ships to all of them at once:

- **Backward compatibility first.** Breaking a public API requires a version bump and a migration note. Prefer additive changes (new parameters with defaults, new modules).
- **Semantic versioning.** Consumers pin a tag (`@v0.4.2`); never re-tag. While the major version is `0`, SemVer permits a *minor* bump to break compatibility — the migration note is what makes that safe, not the version number. See [RELEASING.md](RELEASING.md).
- **No domain logic.** Business entities, service-specific constants, or third-party partner integrations belong in the owning service, not here.
- **No silent failures.** Infrastructure setup errors must be logged or raised, never swallowed.

## Development

```bash
make install      # uv sync --extra all --extra dev
make check        # lint + format check + mypy --strict + tests (what CI runs)
```

`make help` lists every target. See [CONTRIBUTING.md](CONTRIBUTING.md) for
branching, commit and pull-request conventions, and [RELEASING.md](RELEASING.md)
for cutting a release.

### Integration tests

`tests/integration` runs against real Redis, Postgres, Jaeger, LocalStack (S3)
and Keycloak. Each group skips unless its environment variable is set, so a plain
`make test` stays offline.

```bash
make infra-up                 # starts all five, waits until healthy
make test-integration-local   # runs the suite against them
make infra-down               # stops them and deletes the data
```

Point them only at throwaway instances: the Redis fixture calls `FLUSHDB`, the
Postgres one drops and recreates its tables, and the Keycloak realm is
re-imported from scratch.

## License

[MIT](LICENSE) © 2026 Hieu Pham Trung.

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md). By opening a
pull request you agree that your contribution is licensed under the same terms.
