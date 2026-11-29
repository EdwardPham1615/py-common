# `py_common.config`

Settings for every service: `BaseAppSettings`, the per-service groups, and how the environment is resolved.

Part of [py-common](../../../README.md).

## Configuration and environments

`BaseAppSettings` loads `.env` first, then `.env.{environment}`, which
overrides it. The environment itself is resolved in this order:

1. an explicit argument to `resolve_environment()`
2. the real `ENVIRONMENT` process environment variable
3. `ENVIRONMENT` inside `.env`

If none of the three says anything, it **raises** — there is no fourth step. A service
that forgot the variable used to run as `dev` (docs open, production checks skipped,
nothing in any log to say so); now it does not start. For local development put
`ENVIRONMENT=dev` in `.env`, once.

Step 3 matters more than it looks. Declaring `ENVIRONMENT=production` in `.env`
without exporting it is the natural thing to do, and reading only `os.environ`
resolves that to `dev` — so `.env.production` never loads, while `.env` still
sets `settings.environment` to `production`. The service then reports itself as
production, passes `is_production` checks, and talks to development
infrastructure, with nothing in the logs to say so.

An invalid value (`prod`, say) raises and names where it came from, rather than
falling back to `dev` and quietly relaxing security.

In `production` the settings also refuse py-common's own placeholder credentials —
`POSTGRES__PASSWORD` left at `postgres`, `S3__ACCESS_KEY` / `S3__SECRET_KEY`
left at `any` — and name the env keys to set (derived from the field name your settings class gives the group, so `s3:` reads `S3__ACCESS_KEY`). They exist so local development works
with no configuration, which is why a deployment that forgets one starts, connects
and says nothing. `get_environment()` and
`settings.environment` resolve identically, so they cannot disagree, and
start-up fails outright if the env files were chosen for one environment while
the settings claim another.

```bash
ENVIRONMENT=production   # exported, or in .env — either works
```

[`.env.example`](../../../.env.example) is the full reference: every setting this
library reads, with its real default and a note on the ones whose default is
wrong outside a laptop. Copy it into a service and uncomment what you change:

```bash
cp .env.example .env
```

Every key is live and set to the value py-common already uses, so a fresh copy
changes nothing — it starts the service exactly as an empty `.env` would, and a
test keeps that true. Eight keys are commented out instead: those are the
settings whose default is *off*, and no value expresses that — an empty number
fails to parse and an empty string is a different thing from unset. Each shows
an example of the shape it wants. Two things the file spells out that cost
people an afternoon otherwise: nested keys follow the **field name your
service declares** (`postgres: DatabaseSettings` is what makes the prefix
`POSTGRES__`, and only `http`, `server` and `cors` exist without you declaring
them),
and list values must be JSON — `CORS__ORIGINS=a,b` raises `SettingsError` at
start-up, `CORS__ORIGINS=["a","b"]` is the form.

Tests walk the settings classes and the file in both directions, so a setting
added without documenting it — or a key left behind after one is removed —
fails CI rather than a consuming service. A further one asserts that every
settings group `py_common.config` exports is among the classes those checks
walk, since that list is written by hand and would otherwise be the way the
guarantee quietly narrows.

## Database URLs

`DatabaseSettings` builds the URL from its parts, with the user and password
percent-encoded, in three spellings:

| Property | Scheme | For |
|---|---|---|
| `async_dsn` | `postgresql+asyncpg://` | the application engine (`create_engine_and_sessionmaker`) |
| `sync_dsn` | `postgresql+psycopg://` | Alembic and anything else on a synchronous SQLAlchemy engine |
| `libpq_dsn` | `postgresql://` | psycopg or libpq itself: a psycopg pool, LangGraph's `AsyncPostgresSaver` |

Use these rather than editing one into another: a password containing `@`, `:` or `/`
only survives because the encoding is done once, here.
