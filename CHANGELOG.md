# Changelog

All notable changes to py-common are recorded here. This library is shared by
multiple services, so every breaking change carries a migration note.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versioning follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.5.0] - 2026-12-11

### Changed

- **BREAKING:** request bodies over 1 MiB are now rejected with a 413
  (`HTTP__MAX_BODY_BYTES` had no default). Before upgrading, find the routes that take
  more, and exempt them by their exact path:

  ```python
  apply_standard_middleware(app, settings)  # before
  apply_standard_middleware(app, settings, body_limit_exclude_paths=["/upload"])  # after
  ```

  Or raise the limit for every route with `HTTP__MAX_BODY_BYTES`.
- **BREAKING:** `OTEL__FASTAPI_NATIVE` is now `true` by default, so FastAPI traces itself
  and span attributes change (`http.url` becomes `url.query`, for example). Update the
  dashboards and alerts that read them, or keep the old spans with
  `OTEL__FASTAPI_NATIVE=false`. Only a service that passes `settings.otel.fastapi_native`
  is affected; pass it to both `create_base_app` and `setup_telemetry`.

### Added

- Money in `py_common.utils`, with no new dependency: `Currency` (an enum of the ISO 4217
  codes, each with its `decimals`), `decimal_to_minor_units` (`19.99` USD → `1999`,
  never rounded) and `minor_units_to_decimal` (the reverse), and the same two for
  strings: `string_to_minor_units` and `minor_units_to_string`.
- `Country` (ISO 3166-1), `Language` (ISO 639-1) and `Locale` enums in `py_common.utils`.
  `Country.VN.languages` and `Language.VI.countries` go from one to the other.
- `Gender`, `IdDocument` and `normalize_id_number` (passport and Vietnamese citizen ID
  numbers) in `py_common.utils`.
- `py_common.utils.phone.split_phone` (`+84912345678` → `+84` and `912345678`), behind a
  new `phone` extra. The extra also installs `pydantic-extra-types`, which validates phone
  numbers in models; the utils README shows how.

### Fixed

- Spans and metrics of the last seconds were lost on every deploy. `build_lifespan` now
  sends them before the process stops, and waits at most 5 seconds when the collector is
  down. `flush_telemetry()` does the same for a process with no lifespan.
- Only the first SQLAlchemy engine in a process had its queries traced.
- A streamed body over the limit is a 413 behind a FastAPI body parameter too, not a 400.
- A 422 no longer repeats what the client sent: `errors[].input` is gone from the
  response. It could hold a password or an ID number, and end up in proxy logs or
  browser error trackers. `type`, `loc` and `msg` are unchanged. If a client reads
  `errors[].input`, take the value from the request it sent instead.

## [0.4.2] - 2026-12-02

### Added

- `Worker(..., startup_check=None)`: a function run with the settings in the worker's
  main process (`worker_init`) and in beat (`beat_init`). An `Exception` from it is logged
  as `worker_startup_check_failed` and stops the process with
  `SystemExit("refusing to start: ...")`. A receiver that raises on its own does not stop
  anything, because Celery's `Signal.send` swallows the exception. If your service has its
  own `worker_init`/`beat_init` receiver for this, replace it with `startup_check=`.
- `LifespanResource.from_context(name, factory, on_enter=None)`: a resource that is an
  async context manager (a connection pool, LangGraph's checkpointer), entered at startup
  and exited at shutdown. `on_enter` receives what it yields. If `on_enter` raises, the
  context manager is exited before the error propagates, which a hand-written
  `AsyncExitStack` resource had to remember to do because `build_lifespan` only shuts down
  resources whose startup returned.
- `DatabaseSettings.libpq_dsn`: the same URL as `sync_dsn` without SQLAlchemy's driver
  suffix (`postgresql://...`), for psycopg or LangGraph's `AsyncPostgresSaver` directly.

### Changed

- **A worker logging JSON writes only JSON.** A spawned pool child no longer logs
  `child process ... calling self.run()` in Celery's text format before it has this
  library's logging (Celery hands every child that format through `_MP_FORK_LOG*`
  environment variables, which the worker now drops before the pool starts), and the
  shutdown notices Celery prints from its signal handlers (`worker: Warm shutdown
  (MainProcess)`) are ECS lines instead of text between blank lines. Run with
  `celery --quiet` to drop the start-up banner as well. `json_logs=False` keeps Celery's
  output as it was.
- The README is split: the top-level one keeps install, the module table and quick
  usage, and each module's details moved to `src/py_common/<module>/README.md`. A link
  to an anchor in the old README (`#idempotency-keys`, `#celery-workers`, ...) now lands
  at the top of the page; follow the module table from there.

## [0.4.1] - 2026-11-06

### Changed

- **A `Worker` now configures snowflake ids itself, one per pool process.** When the
  settings declare `snowflake`, every prefork child calls `configure_snowflake` with
  `snowflake.worker_id` + its index in the pool (0 for the solo pool and eager mode).
  Before, all children shared one id, so two of them issuing an id in the same
  millisecond issued the same id and the second insert failed on the primary key.

  What this changes for you: `SNOWFLAKE__WORKER_ID` on a worker is the **first id of a
  range** as wide as the pool (`--concurrency`, or the `max` of `--autoscale`), so give the
  API and other workers ids outside it — API 0, worker 1–8, the next worker 9, … A
  `Runtime` that already calls `configure_snowflake` can drop that call (if it stays, it
  runs after the worker's and wins). `Worker(..., configure_snowflake=False)` restores the
  old behaviour. A child whose id would pass 1023 logs `snowflake_worker_id_out_of_range`
  and cannot make ids.

  Not a break for a service that sets no `snowflake` group. For one that does and runs a
  pool, the old behaviour was a latent bug.

### Added

- `Worker(..., beat_service_name=None)`: beat's spans and log lines carry `<app_name>-beat`
  instead of the pool's `<app_name>-worker`.

### Fixed

- `WorkerHost` declares `worker` and `redis` as read-only properties, and
  `WorkerRuntime.settings` is one too, so a settings class whose `worker` is a *subclass* of
  `WorkerSettings` passes `mypy --strict` (`Worker(...)`, `WorkerRuntime.__init__`) and a
  `WorkerRuntime` subclass can redeclare `settings: MySettings`, each without a
  `# type: ignore`.

## [0.4.0] - 2026-11-05

### Added

- Snowflake ids in `py_common.utils`: `SnowflakeGenerator`, `configure_snowflake`,
  `new_snowflake_id`, `snowflake_timestamp_ms`, plus a `SnowflakeSettings` group
  (`SNOWFLAKE__WORKER_ID`). Moved from the first consumer's own copy, with the same
  bit layout (41 time / 10 worker / 12 sequence) and the same default epoch
  (2026-01-01), so ids it has already stored stay valid.

  One deliberate difference: `new_snowflake_id()` raises `RuntimeError` until
  `configure_snowflake()` has been called, where the copy it came from defaulted to
  worker 0. Two processes that forgot to configure would share that id and collide.

  Ids above 2**53 must reach JavaScript as strings; the module docstring and README
  say how.

- `ObjectStorageClient` gains the three calls the first consumer made on the raw
  client:

  - `head_object(key)` returns an `ObjectInfo` (size, content type, last modified),
    or `None` when the key is missing. Only a missing key is `None`; a denied or
    failed HEAD still raises, so "absent" cannot be confused with "could not ask".
  - `list_objects(prefix, *, older_than=None)` is an async iterator of pages of
    `ObjectInfo`, optionally keeping only objects modified before a timezone-aware
    cutoff.
  - `get_presigned_url(..., content_length=)` signs the byte count into a presigned
    PUT, so AWS S3 refuses a file of any other size. With a method other than
    `put_object` it raises `ValueError`, unlike `content_type`, which is ignored
    there: a size limit that silently does nothing is worse than none.

  Additive. Measured against LocalStack: the signature does carry `content-length`,
  but LocalStack does not enforce it (10 bytes against a URL signed for 5 answers
  200), so the integration test asserts on the signed headers and the README says
  to check the server you deploy.

- `setup_tracing()` and `shutdown_tracing()` in `py_common.telemetry`: the tracer
  provider, the OTLP exporter and the client-library instrumentors (httpx, Redis,
  pymongo, Celery) without needing a FastAPI app, so a worker, a beat scheduler or a
  script is traced like a service. `setup_telemetry(app, ...)` is now metrics, then
  `setup_tracing`, then the app, and `shutdown_telemetry()` calls `shutdown_tracing()`.
  Behaviour of the existing calls is unchanged.

  Call it in the process that does the work: under spawn (macOS pool children) a
  child inherits no provider, so a worker starts it from `worker_process_init`.
  (The first version of this note claimed a provider built before a fork exports
  nothing from its children. On opentelemetry-sdk 1.45 it does, because the SDK
  re-creates its batch thread in the child; the claim was untested and is withdrawn.)
  `instrument=` picks which client libraries to trace; an unknown name raises
  instead of silently tracing less.

- Exported spans no longer carry credentials in their URLs. The httpx and FastAPI
  instrumentors record the full URL, query string included, as `http.url` (FastAPI's
  built-in telemetry as `url.query`), so `?key=…`, `?token=…` or a presigned S3
  signature went to the collector and from there to whatever retains traces.
  `setup_tracing` now exports through `RedactingSpanExporter`, which replaces the
  value of `key`, `token`, `code`, `state`, `password`, `signature`, `X-Amz-Signature`,
  `X-Amz-Credential` and `X-Amz-Security-Token` with `REDACTED` (exact names, any
  case) and blanks `Authorization` / `Cookie` headers when an instrumentor captures
  them. New setting `OTEL__REDACT_QUERY_PARAMS` adds names; the built-ins cannot be
  removed. Pass `settings.otel.redact_query_params` as `redact_query_params=`.

  Only that rewrite, nothing for Redis: `RedisInstrumentor` already records
  `SET ? ? ?`, which an integration test now pins. Span events (an exception's
  message) are free text and are not scrubbed.

  The traces you already hold from before this release still contain what they
  contained.

- `ObjectStorageClient` calls are traced. Each of `put_object`, `get_object_bytes`,
  `delete_object`, `head_object`, `list_objects` and `get_presigned_url` emits a
  client span named like the S3 operation (`s3 PutObject`, `s3 ListObjectsV2`, …)
  with `rpc.system`, `rpc.service`, `rpc.method`, `aws.s3.bucket` and, where known,
  `py_common.s3.size_bytes`; a listing also records its page and object counts.
  aiobotocore has no instrumentor (botocore's patches the synchronous client), so
  until now an S3 call was a gap in every trace that went through one.

  Deliberately not recorded: the object key (they routinely embed user ids and file
  names) and any presigned URL (a bearer credential). A `head_object` that finds
  nothing is an answer, not an error, and its span says `py_common.s3.found=false`.
  Costs nothing without a tracer provider.

- `OTEL__FASTAPI_NATIVE` / `fastapi_native=` on `setup_telemetry` and `create_base_app`
  to use FastAPI's built-in OpenTelemetry (0.142 and later) instead of
  `FastAPIInstrumentor`. Off by default; on a FastAPI without it the option falls
  back to the instrumentor and logs `fastapi_native_unavailable`.

  `create_base_app(fastapi_native=True)` builds the app with `telemetry={"metrics":
  False, "exclude": <probes>}` (`fastapi_native_config()`). Measured on FastAPI
  0.162: the built-in records `http.server.request.duration` and
  `http.server.active_requests` — the instruments `MetricsMiddleware` already
  records — so leaving its metrics on counts every request twice. FastAPI does not
  double-trace when `FastAPIInstrumentor` is also present (it detects it and steps
  aside), so the default path is unchanged. `setup_telemetry` warns if it finds a
  native app whose metrics were left on. A `telemetry=` you pass to
  `create_base_app` yourself wins.

- The `worker` extra (`py_common.worker`): Celery workers that run this library's async
  code. `Worker(name, settings, ...)` builds the Celery app from `WorkerSettings`
  (`WORKER__*`) with JSON-only messages, late acknowledgement and one message
  prefetched; `@worker.task(name, lock=...)` registers an `async def job(runtime, ...)`
  with exponential back-off and jitter, and runs it on one event loop per worker
  process with a `WorkerRuntime` (Redis, optional engine, `uow()`) built on first use.
  Tasks that run out of retries are dead-lettered to a Redis list, with
  `list_dead_letters` and `requeue_dead_letters`; `lock=True` takes a non-blocking
  Redis lock so a scheduled run and a manual one never overlap. Task name, id and retry
  count are bound to every log line as `task.name`, `task.id`, `task.retries`.

  It carries the fixes found running a real worker on macOS, each pinned by a test that
  starts an actual prefork worker (spawn and fork): `FORKED_BY_MULTIPROCESSING`, so
  spawned children do not fail every task; and logging installed through Celery's
  `setup_logging` signal, which both formats child output as ECS JSON and keeps
  Celery's stdout redirect (which silences a child after its first task) off. Tracing
  starts in each child and in beat, and a task's span is a child of the span that sent
  it, verified against Jaeger.

  `kombu>=5.7.0` is the extra's floor. Earlier releases died on the first lost Redis
  connection when paired with redis-py 7+; 5.7.0 is the first stable release that
  accepts the keywords redis-py passes to `disconnect()` (a test reads both installed
  sources and fails if a pairing reintroduces it). It also admits redis < 9, so nothing
  has to hold the cache extra's redis below 6.5 for Celery any more.

### Breaking

- **BREAKING** — a missing `ENVIRONMENT` is now an error instead of `dev`.

  `resolve_environment()` (and so `get_environment()` and every `BaseAppSettings`)
  checks the argument, the process environment, then `.env`; when none says
  anything it raises, where it used to answer `dev`. The `environment` field of
  `BaseAppSettings` lost its default for the same reason, so passing `_env_file=`
  does not reopen the hole.

  The fallback was the bug. A staging service that merely forgot the variable ran
  as development — API docs open, every production check skipped — and nothing in
  any log said so. Found by the first consumer's security review, which had to
  guard against it in the service.

  **Migration:** put `ENVIRONMENT=dev` in the `.env` of every development
  checkout, and in the test environment of any suite that builds a
  `BaseAppSettings` (an autouse fixture calling `monkeypatch.setenv("ENVIRONMENT", "dev")` in
  `conftest.py` is enough; this repository's own does exactly that). Services
  deployed with `ENVIRONMENT` already set are unaffected.

- **BREAKING** — in `production`, `BaseAppSettings` refuses to start while a
  credential still has py-common's placeholder value: `POSTGRES__PASSWORD` left at
  `postgres`, `S3__ACCESS_KEY` or `S3__SECRET_KEY` left at `any`. The error
  names every offender by the env key to set. `dev` and `staging` are unchanged.

  **Migration:** set real values for those keys in production. A service that was
  genuinely running on `postgres` / `any` in production should read this as the
  finding it is.

### Changed

- Dependency floors are now the lowest versions the test suite actually passes
  on, not whatever the lockfile last moved to. Dependabot's 2026-09-13 bump
  (`b55aff8`) raised thirteen floors together with the lock, so v0.3.0 promised
  `redis>=8.1.0` and `fastapi>=0.141.1` with no feature behind either. The one that
  bit: `redis>=8.1.0` cannot sit beside Celery's `kombu` (measured by the first
  consumer).

  | Package | v0.3.0 | now | why not lower |
  |---|---|---|---|
  | pydantic | 2.13.5 | 2.12.0 | 2.11 needs `pydantic-core` 2.33, which has no Python 3.14 wheel |
  | pydantic-settings | 2.15.0 | 2.9.0 | |
  | python-dotenv | 1.2.3 | 1.0.0 | |
  | anyio | 4.15.1 | 4.0.0 | |
  | fastapi | 0.141.1 | 0.115.10 | 0.115.0 caps `starlette<0.39`, below our floor |
  | starlette | 1.6.0 | 0.46.0 | |
  | grpcio | 1.83.1 | 1.75.1 | first release with Python 3.14 wheels |
  | alembic | 1.19.2 | 1.14.0 | |
  | redis | 8.1.0 | 5.0.8 | 5.0.0 has no `aclose()`; up to 5.0.7 the idempotency tests fail |
  | ruff (dev) | 0.16.6 | 0.16.0 | first release that formats Markdown, which `make format-check` relies on |
  | mypy (dev) | 2.3.1 | 1.16.0 | |
  | pre-commit (dev) | 4.6.2 | 4.2.0 | |
  | httpx2 (dev) | 2.12.0 | 2.0.0 | first stable release |

  Nothing here changes what the locked, tested set resolves to: `uv.lock` is
  untouched apart from the recorded specifiers.

  One floor goes **up**: `opentelemetry-exporter-prometheus` from `0.55b0` to
  `0.63b0`. `setup_metrics(prometheus=True)` passes `registry=` to the reader, which
  earlier releases reject with a `TypeError` — the declared floor was never true.

  The `lowest-direct` job in CI (new, runs on every pull request) installs these
  floors, runs lint, mypy and the offline suite, and checks each extra on its own at
  its lowest versions, so a floor can no longer drift without a test noticing.

- The lockfile now tests FastAPI **0.162.0**, the newest release older than seven
  days, where it tested 0.141.1. The floor is unchanged by this (0.115.10, above);
  the suite runs on both ends, the lock and `lowest-direct`.

  One thing a newer FastAPI does that older ones cannot: from 0.142 it ships its own
  OpenTelemetry, and as soon as a meter provider exists it records
  `http.server.request.duration` and `http.server.active_requests` under the scope
  `fastapi` — the same two names `MetricsMiddleware` uses. The metrics tests now
  read only the `py_common` scope; see the entry on the FastAPI integration for what
  the library does about the duplicate.

## [0.3.0] - 2026-09-28

### Added

- `Repository.get_or_raise(entity_id, *, detail=None)` — fetch by primary key or
  raise `AppError.not_found`. The four lines it replaces (fetch, test for `None`,
  raise, return) were written once per id-based route in every service, and again
  in every gRPC servicer, which has no dependency injection to hide them behind.

  ```python
  order = await repo.get_or_raise(order_id, detail=f"No order {order_id}")
  ```

  `AppError` rather than `HTTPException`, because persistence does not know it is
  behind HTTP: `py_common.http` renders `ErrorCode.NOT_FOUND` as a 404 problem
  document and a gRPC servicer maps the same error to `StatusCode.NOT_FOUND`.

  Concrete on the ABC, so `InMemoryRepository` and every existing
  `SqlAlchemyRepository` subclass inherit it with no change. Additive — nothing
  abstract was added, so no implementation breaks.

  There is no `error=` parameter for raising something else; a caller who needs a
  403 that avoids confirming the resource exists still writes the explicit form.
  Adding the parameter later is additive, whereas shipping it with nothing using it
  would be surface this library then has to keep.

- `ClientCredentialsTokenProvider` and `KeycloakTokenValidator` take an optional
  `transport`, and both build their client with `create_http_client` instead of a
  bare `httpx.AsyncClient`.

  Two things follow. The token fetch now gets the same connect retries and
  `X-Request-ID` propagation as every other outbound call — it sits on the critical
  path of those calls and was the one hop in the chain with neither. And it is
  testable: a consumer testing its own API client with `httpx.MockTransport` used to
  reach the real network for the token, and had to subclass the provider to stop it.

  ```python
  transport = httpx.MockTransport(handler)
  provider = ClientCredentialsTokenProvider(settings.keycloak, transport=transport)
  ```

  Pass a `CircuitBreakerTransport` here to gate the token endpoint on a breaker.
  On the validator, `transport` reaches `fetch_openid_config` only — the JWKS fetch
  happens inside `PyJWKClient`, which uses `urllib` rather than httpx.

  Additive: both parameters default to `None` and the request on the wire is
  unchanged apart from the correlation header.


### Fixed

- The access log can name the caller. `RequestContextMiddleware` has always read
  `request.state.user.sub` into the log's `user.id` field, but nothing in the
  library wrote that field — it was documented and never populated, so a service
  either added its own dependency to bind the claims or accepted an access log
  that could not say who did anything.

  `Auth.current_user` and `Auth.optional_user` now publish the decoded claims on
  `request.state.user`. Additive, and it costs no extra token decode: the closures
  are still built once, so FastAPI's per-callable dependency cache still resolves
  them a single time per request.

  `optional_user` writes the field only when a token was actually presented, so an
  anonymous request leaves `user.id` absent rather than present and empty.


- `setup_logging` now adopts uvicorn's own loggers, so the log format holds
  however the process was started. Under the `uvicorn` CLI, uvicorn applies its
  `LOGGING_CONFIG` via `dictConfig` **before importing the app**, giving the
  `uvicorn` logger its own handler and `propagate: False` — so replacing the root
  handler never reached it, and uvicorn's startup and shutdown lines stayed plain
  text in an otherwise ECS stream. A shipper parsing one JSON object per line
  drops exactly the lines you want during an incident.

  `run_uvicorn` already avoided this by passing `log_config=None`; nothing stopped
  a consumer from using the CLI.

  `uvicorn.access` is deliberately **not** adopted. `RequestContextMiddleware`
  already emits the access log, so letting uvicorn's through as well would put two
  access lines on every request; it stays silenced by level.

### Changed

- **BREAKING** — the JSON log line carries the logger's name as `log.logger`
  instead of `logger`.

  Before / after, same line:

  ```json
  {"@timestamp": "...", "log.level": "info", "logger": "app.orders", "message": "created"}
  {"@timestamp": "...", "log.level": "info", "log": {"logger": "app.orders"}, "message": "created"}
  ```

  `log.logger` is what ECS calls that field. `structlog.stdlib.add_logger_name`
  writes a top-level `logger` and `ecs_logging` passes unknown keys through
  untouched, so the name has always arrived under a field no ECS mapping defines:
  greppable, but not *the* field, so "group by logger" in Kibana found nothing and
  a strict agent treated it as an unmapped extra.

  **Migration:** anything selecting on this field needs the new name — saved
  searches, dashboard filters, log-based alerts, and any index template or
  ingest pipeline that named `logger` explicitly. Nothing in application code
  changes; `get_logger("name")` is untouched.

  The nested shape rather than a flat `"log.logger"` key is what `ecs-logging`'s
  own `StdlibFormatter` emits for this field, so the mixed document (`log.level`
  dotted beside a `log` object) is the reference implementation's, not ours.

  The console renderer still uses `logger`, and that is deliberate:
  `ConsoleRenderer` gives the key a column of its own after the level, and
  renaming it there would demote the name to a trailing `log={'logger': ...}`
  pair. `json_logs=False` output is unchanged.

- **BREAKING** — `persistence` now declares `sqlalchemy[asyncio]>=2.0.52,<2.1`
  instead of an open-ended floor. A service already resolving 2.1.x cannot install
  this version until the ceiling moves.

  The ceiling exists because of the *instrumentor*, not SQLAlchemy:
  `opentelemetry-instrumentation-sqlalchemy` declares
  `sqlalchemy >= 1.0.0, < 2.1.0` — still true of 0.66b0, the newest release as of
  2026-09-27 — and against 2.1 it refuses to instrument, logging one error at
  startup and then producing **no database spans at all**. So 2.1 was never
  working; it was failing silently. Being unable to install is the louder of the
  two.

  Measured: with the ceiling a fresh resolve gives 2.0.54, without it 2.1.1.


- `assert_routes_protected` counted a route with *optional* authentication as
  protected. A route depending on `Auth.optional_user` lets an anonymous caller
  through, but it declared the same `HTTPBearer` scheme as `Auth.current_user`,
  so the generated document was identical and the audit reported success on an
  endpoint anyone could call — the one thing that helper exists not to do.

  `Auth.optional_user` now declares its own scheme, exported as
  `py_common.security.OPTIONAL_AUTH_SCHEME`, and the check treats a route whose
  only requirement is that scheme as open. Nothing about who may call such a route
  changed; both dependencies still read the same header.

  **This can newly fail a consumer's suite**, which is the point: list
  optional-auth routes in `public_paths`/`public_prefixes`. A route that is on a
  `protected_router` *as well* stays protected — the router's guard demands a
  token, and the check asks whether any declared requirement does.

  The OpenAPI document also gains an `OptionalBearer` security scheme, visible as
  a second entry in Swagger's Authorize dialog.


- `py-common[migrations]` could not import `py_common.persistence.migrations`. It
  failed with *"The SQLAlchemy asyncio module requires that the Python 'greenlet'
  library is installed"* — because importing that submodule runs
  `persistence/__init__.py`, which imported `engine` and therefore
  `sqlalchemy.ext.asyncio`, whose `greenlet` dependency only the `persistence`
  extra's `sqlalchemy[asyncio]` brings. The Alembic helpers are synchronous and
  need none of it.

  `persistence/__init__.py` now resolves its re-exports on first access, like
  `runtime` and `http` since 0.2.1. No public name moved.

  It went unnoticed because whether it fails depends on what a fresh resolve
  happens to pull in; CI stayed green while a local run went red.
  `scripts/check-extras-isolation.sh` resolves fresh, which is how it surfaced.

- `scripts/check-extras-isolation.sh` now also imports `py_common.testing.routes`
  (under `http`) and `py_common.testing.tokens` (under `security`). They are
  public API a consumer imports in its own test suite and each carries its own
  extra, so leaving them out left a hole exactly where a helper is most likely to
  reach across packages.


## [0.2.1] - 2026-09-18

### Fixed

- Four extras could not import the modules they promise. Installing exactly
  what the README documents was enough to hit it:

  | install | import | 0.2.0 |
  |---|---|---|
  | `py-common[http]` | `py_common.http.middleware` | `No module named 'redis'` |
  | `py-common[runtime]` | `py_common.runtime` | `No module named 'opentelemetry.exporter'` |
  | `py-common[persistence]` | `py_common.persistence` | `No module named 'fastapi'` |
  | `py-common[persistence]` | `py_common.persistence.migrations` | `No module named 'httpx'` |

  The `http` one took out `apply_standard_middleware`, which is the entry point
  that module exists for and the first thing README's "Quick usage" calls.

  The cause was the same in every case: a package `__init__` importing all of
  its submodules eagerly. Python executes that file whenever anything imports
  *any* submodule, so the package's whole dependency set became every
  importer's dependency set — `py_common.persistence.pagination` reaching for a
  cursor helper was paying for `httpx`, and the HTTP metrics middleware was
  paying for the OTel SDK.

  `py_common.runtime` and `py_common.http` now resolve their re-exports on first
  access (PEP 562), `py_common.http.middleware` defers only the `idempotency`
  names, and `setup_telemetry` imports the OTel SDK in its own body the way it
  already did for the instrumentors. Every public name is reachable exactly as
  before; `from py_common.runtime import create_base_app` is unchanged.

  No API changed, so there is nothing to migrate — but a service that worked
  around this by installing extras it does not use can stop.

- `scripts/check-extras-isolation.sh` installs each extra alone and imports what
  it promises, wired into CI as its own job. The unit suite runs under
  `--extra all`, so it structurally cannot catch this class of bug: every
  optional dependency is present and a module reaching outside its extra looks
  fine.

## [0.2.0] - 2026-09-18

### Added

- `KEYCLOAK__ALLOWED_AZP` — client ids allowed to have obtained the token, read
  from the `azp` claim and checked by `KeycloakTokenValidator`. Empty (the
  default) accepts any, so nothing changes until it is set. This is the check
  `verify_aud` is widely assumed to perform and does not: Keycloak fills `aud`
  from the clients the *subject holds roles on*, so any client in the realm can
  obtain a token your API accepts for any user holding a role there. A token
  with no `azp` is rejected once a list exists.

- `KEYCLOAK__TOKEN_SCOPE` — scopes to request with the `client_credentials`
  grant, sent by `ClientCredentialsTokenProvider`. Unset, no `scope` parameter
  is sent and the request is unchanged. Without it a service-account token
  carries only its client's default scopes, so no `HasScope` rule naming a
  business scope could pass for a service-to-service caller. See README's
  "Scoping a service token" for the realm configuration it needs.

- `protected_router(auth, ...)` and `internal_router(settings, ...)` build an
  `APIRouter` whose routes are authenticated as a family, nested routers
  included, and whose requirement reaches the OpenAPI document so Swagger's
  Authorize button works. Authentication belongs on the router because the only
  realistic mistake is forgetting it, which publishes an endpoint with nothing
  failing to say so.

- A composable authorization algebra — `HasRole`, `HasScope`, `Custom`, combined
  with `|` and `&` — passed to `Auth.requires(...)` on the route that needs it.
  `require_roles` and a hypothetical `require_scopes` could never between them
  express `role OR scope`; this can. A failed check answers 403 naming the rule.

- `TokenClaims.scopes` (from the standard `scope` claim) and `TokenClaims.roles`
  (realm and client roles as one set).

- `HTTP__INTERNAL_API_KEY` guards `internal_router` with an `X-API-Key` header.
  Unset installs no check, which the router logs at construction.

- `py_common.testing.routes.assert_routes_protected(app, ...)` fails a consuming
  service's test suite, naming every operation that declares no security scheme.
  Requires the `http` extra.

- `issue_test_token(..., scopes=[...])`.

### Changed

- **BREAKING** — the distribution is renamed `pycommon` → **`py-common`**, and
  the import package `pycommon` → **`py_common`**.

  ```python
  # before
  from pycommon.security import Auth

  # after
  from py_common.security import Auth
  ```

  ```toml
  # before
  dependencies = ["pycommon[all] @ git+https://github.com/EdwardPham1615/pycommon.git@v0.1.0"]

  # after
  dependencies = ["py-common[all] @ git+https://github.com/EdwardPham1615/py-common.git@v0.2.0"]
  ```

  The repository moved with it, from `pycommon` to `py-common`. GitHub redirects
  the old path, so an existing clone or link keeps working — but the URL above is
  the one to write down, and the wheel now carries it in `Project-URL` metadata
  so a built artifact can be traced back to this repository rather than to the
  unrelated `pycommon` on PyPI. Note the two spellings: `py-common` wherever a distribution is named (install commands,
  extras, error messages telling you what to install), `py_common` wherever
  Python is — a hyphen is not a valid identifier.

  Why: `pycommon` is taken on PyPI by an unrelated project, so `pip install
  pycommon` fetches a stranger's package, and tooling reported spurious updates
  for it. `py-common` and `py_common` are both unclaimed.

- **BREAKING** — `create_auth_deps(validator)` is replaced by `Auth`. There is
  no shim; the import fails loudly.

  ```python
  # before
  get_current_user, require_roles = create_auth_deps(validator)


  @app.get("/me", dependencies=[Depends(get_current_user)])
  async def me(): ...


  # after
  auth = Auth(validator)
  api = protected_router(auth, prefix="/api/v1")


  @api.get("/me")
  async def me(): ...
  ```

  `auth.current_user` and `auth.require_roles(...)` behave as the old pair did,
  so a service that prefers per-route dependencies can keep them and only swap
  how they are obtained.

- **BREAKING** — `requires-python` is now `>=3.14`, up from `>=3.13`. A service
  on 3.13 cannot install this version; upgrade the service's interpreter, or
  stay on a tag published before this change.

  The floor now tracks the current stable release rather than the oldest one
  still receiving fixes. Python 3.13 left its bugfix window on 2026-10-01 and is
  security-only until 2029; 3.14 has bugfix support until 2027-10. Nothing in
  the library needed 3.14 — the whole suite, including the integration group,
  passes identically on both — so this is a support commitment, not a feature
  gate, and it is being made now because raising a floor is cheap while nothing
  consumes the library and expensive once services pin tags.

  Python 3.15 was evaluated and is not usable yet: `psycopg-binary` publishes no
  `cp315` wheel, and `asyncpg`, `uvloop`, `httptools` and `lupa` have none either
  — they install only by compiling from source, which a slim container image
  cannot do. Worth revisiting once those ship.

- `ruff` now targets `py314`, which reformats `except (A, B):` to `except A, B:`
  (PEP 758). One occurrence today, in `cache/cached.py`.

- `security.keycloak._unauthorized` is now public as `unauthorized`, so both
  auth paths raise the same 401.

- A 403 now names the requirement that failed
  (`Insufficient permissions; requires: role:admin`) instead of a bare
  "Insufficient permissions". This tells an authenticated caller what the policy
  is — deliberate, on the grounds that an undebuggable 403 costs more on an
  internal platform.

## [0.1.0] - 2026-09-13

First release. pycommon is the shared platform layer for internal FastAPI
services — configuration, logging, telemetry, errors, security, HTTP, cache,
runtime and persistence — so that each service writes its domain logic and not
its plumbing.

Install what you use: every subpackage maps to an optional extra
(`http`, `storage`, `security`, `telemetry`, `grpc`, `runtime`, `persistence`,
`migrations`, `cache`, `profiling`; `all` pulls everything). Only
`pydantic`, `pydantic-settings`, `structlog`, `ecs-logging`,
`opentelemetry-api`, `anyio` and `tenacity` are always installed. Python 3.13,
MIT licensed.

### Added

- **`config`** — `BaseAppSettings` plus nested settings groups for Postgres,
  Redis, Keycloak, OTel, S3 and the profiler, addressed through
  `POSTGRES__HOST`-style env keys. Environment resolution is layered and
  strict: explicit argument, then the real `ENVIRONMENT` variable, then
  `ENVIRONMENT` inside `.env`, then `dev`. An invalid value raises and names
  where it came from rather than falling back to `dev` and quietly relaxing
  security, and start-up fails outright if the env files were chosen for one
  environment while the settings claim another. `.env.example` documents all 77
  keys, with tests that keep it from drifting from the code.

- **`logging`** — ECS-shaped JSON through `structlog` + `ecs-logging`,
  correlated with OTel trace and span IDs. Third-party libraries logging
  through stdlib come out in the same shape rather than as unparseable text.
  `current_request_id()` is the single reader of the request ID, so no two
  parts of a response can disagree about it.

- **`errors`** — `ErrorCode` and `AppError` factories rendering RFC 9457
  Problem Details, including `TIMEOUT`, `PAYLOAD_TOO_LARGE` and `IDEMPOTENCY`,
  and `error_code_for_status()` for mapping an HTTP status back to a code.

- **`http`** — Problem Details handlers covering `AppError`,
  `RequestValidationError`, `HTTPException` and anything unhandled, so every
  error response is `application/problem+json` with `WWW-Authenticate` and
  `Retry-After` preserved and no internals leaked; a `/problems` documentation
  router; the `ApiResponse` envelope; offset and cursor pagination; readiness
  and liveness endpoints whose checks run concurrently; and an httpx client
  factory with a circuit-breaker transport that opens on connection failures
  and timeouts, not only on 5xx.

- **`http.middleware`** — `apply_standard_middleware` attaches the stack in the
  one order that works: CORS, security headers, RED metrics, request context
  (request ID, access log, unhandled-exception rendering), gzip, timeout, body
  limit, idempotency. Error responses keep their `X-Request-ID`, CORS and
  security headers; unhandled exceptions are logged once and still appear in
  the access log as 500s. Opt-in pieces are settings, not arguments:
  `HTTP__TIMEOUT_SECONDS`, `HTTP__MAX_BODY_BYTES`, `HTTP__GZIP_MIN_SIZE`,
  `HTTP__CONTENT_SECURITY_POLICY`, `HTTP__HSTS`. The access log and the
  rate limiter share one definition of the caller's address, which is not
  taken from a spoofable header.

- **`cache`** — a Redis client factory that sets the timeouts redis-py omits by
  default; `Cache` and the `@cached` decorator with stampede protection; a
  distributed lock with auto-extend that does not leak the lock when the
  extension fails; and fixed-window and sliding-window rate limiters with a
  `"100/minute"` DSL, `X-RateLimit-*` headers, a bounded in-memory
  implementation for dev, and Lua scripts sent once rather than per request.
  The limiter and cache fail *open* when Redis is unreachable and mark the
  response degraded, because a limiter that 500s is worse than one that lets
  traffic through.

- **`security`** — Keycloak JWT validation against JWKS, with exactly one
  refresh on an unknown `kid` (key rotation) and none on an expired or forged
  token; RBAC dependencies that answer 401 for "not authenticated" and 403 for
  "authenticated, not permitted"; and a `client_credentials` token provider
  that caches, renews before expiry, and holds a lock so a cold start does not
  stampede the identity provider.

- **`telemetry`** — OpenTelemetry traces *and* metrics over OTLP, instrumentors
  for FastAPI, httpx, Redis, SQLAlchemy and gRPC, RED metrics for both HTTP and
  gRPC, an optional Prometheus scrape endpoint, `setup_metrics` for processes
  with no FastAPI app, flush-on-shutdown, and an opt-in profiler. A missing or
  failing instrumentor never stops a service from starting.

- **`runtime`** — the FastAPI app shell, a lifespan composer, a gRPC server and
  channel pool with request-ID interceptors on all four RPC shapes, a uvicorn
  runner driven by `SERVER__*`, and connection draining on `SIGTERM` so a
  rolling deploy stops dropping in-flight requests.

- **`persistence`** — engine and sessionmaker with pool recycling ahead of
  proxy idle timeouts, structured query logging that records failures and does
  not leak bind parameters by default, `Base` with a shared naming convention,
  thin Alembic helpers (`current_revision()` returns the revision rather than
  printing it), `Repository`/`UnitOfWork`, offset and cursor pagination, and
  `UUIDv7PrimaryKeyMixin` / `TimestampMixin` / `SoftDeleteMixin`.

- **`utils`** — `retry_async`, `new_nanoid` / `new_uuid7`, `Clock` and
  `FixedClock`, and `AsyncCircuitBreaker`.

- **`testing`** — `FakeUnitOfWork`, `InMemoryRepository` and a JWT test-token
  factory, so a consuming service can test its auth and its data layer without
  standing up either.

- **`lifecycle`** — a process-wide draining flag shared by the HTTP and gRPC
  layers, so both stop accepting traffic together.

### Development

- Integration tests against real Redis, Postgres, Jaeger and MinIO, with
  `docker-compose.yaml` and `make infra-up` / `make test-integration-local`
  to run them in one command. The unit suite runs against `fakeredis` and
  `aiosqlite` and needs no services.
- CI runs lint, `mypy --strict`, the full suite against those services, and a
  dependency audit as a separate job. Coverage is gated at 85% and currently
  sits at 91%.
