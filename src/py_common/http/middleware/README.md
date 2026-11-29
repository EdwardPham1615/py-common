# `py_common.http.middleware`

The middleware stack and the HTTP behaviour configured under `HTTP__`: proxies, CSP, compression, rate limits, idempotency, body limits, timeouts.

Part of [py-common](../../../../README.md).

## Middleware configuration

Everything that differs between deployments is a setting, not a function
argument, so an operator changes it without asking for a release. Three nested
groups are on `BaseAppSettings` itself, since every HTTP service needs them:

| Env key | Default | What it does |
|---|---|---|
| `HTTP__TIMEOUT_SECONDS` | unset | per-request ceiling; unset installs no timeout |
| `HTTP__CONTENT_SECURITY_POLICY` | unset | CSP header; unset emits none |
| `HTTP__HSTS` | `true` | emit HSTS on HTTPS requests |
| `HTTP__HSTS_MAX_AGE` | `31536000` | HSTS max-age |
| `HTTP__MAX_BODY_BYTES` | unset | reject request bodies larger than this |
| `HTTP__GZIP_MIN_SIZE` | unset | gzip responses at least this many bytes; unset installs no compression |
| `HTTP__IDEMPOTENCY_TTL_SECONDS` | `86400` | how long a replayable response is kept |
| `HTTP__PROBLEM_TYPE_BASE_URL` | unset | prefix for RFC 9457 `type` URIs; unset emits path-absolute ones |
| `CORS__ORIGINS` | `["http://localhost:5173"]` | allowed browser origins (JSON array) |
| `CORS__ALLOW_CREDENTIALS` | `true` | allow cookies / `Authorization` cross-origin |
| `CORS__ALLOW_METHODS` / `CORS__ALLOW_HEADERS` | `["*"]` / `["*"]` | allowed methods and headers |
| `SERVER__HOST` / `SERVER__PORT` | `0.0.0.0` / `8000` | uvicorn bind |
| `SERVER__FORWARDED_ALLOW_IPS` | unset | peers whose `X-Forwarded-*` to trust |
| `SERVER__DRAIN_DELAY_SECONDS` | `0` | keep serving this long after SIGTERM |

```python
apply_standard_middleware(app, settings)  # reads settings.http and settings.cors
run_from_settings("main:app", settings.server)
```

Every default is off or safe. A timeout nobody chose would turn working slow
endpoints into 504s on upgrade, and a CSP nobody chose would blank out `/docs`.

`metrics` stays an argument to `apply_standard_middleware` rather than becoming
a setting: whether a service records HTTP metrics at all is structural, not
something that differs between staging and production.

## Deploying behind a proxy

**If you run behind an ingress or load balancer, you must tell the ASGI server which peers to trust** — otherwise three things fail silently.

uvicorn only honours `X-Forwarded-For` / `X-Forwarded-Proto` when the immediate peer is listed in `forwarded_allow_ips`, which defaults to `127.0.0.1`. In Kubernetes the peer is the ingress pod, never loopback, so the headers are ignored and:

- `scope["scheme"]` stays `http`, so **`SecurityHeadersMiddleware` never emits HSTS** even though `hsts=True` is the default
- `scope["client"]` stays the ingress address, so **every anonymous caller shares one rate-limit bucket** — `build_rate_limit_dep(..., times=10, seconds=60)` on `/login` becomes a global 10/min for the whole internet, which one bot can exhaust for everyone
- access logs record the ingress address instead of the caller

Fix it once, at the server:

```bash
FORWARDED_ALLOW_IPS='10.0.0.0/8'   # or the ingress CIDR / '*' if the proxy is the only reachable peer
```

or explicitly:

```python
run_from_settings("main:app", settings.server)  # SERVER__FORWARDED_ALLOW_IPS
```

Prefer the narrowest value that matches your proxy. `'*'` trusts `X-Forwarded-For` from *any* peer, which is safe only when nothing but the proxy can reach the port.

py-common reads the resolved value through a single helper, `py_common.http.middleware.client_ip`, shared by the access log and the rate-limit dependency so both always agree on who the caller is. It deliberately never parses `X-Forwarded-For` itself: any client can send that header, and trusting it unconditionally lets callers forge their own address in your logs and rate-limit buckets.

## Content Security Policy

`SecurityHeadersMiddleware` emits the OWASP baseline headers by default;
`Content-Security-Policy` is opt-in because there is no value that is right for
every service. The policy a JSON API wants blanks out Swagger UI and ReDoc,
which load their assets from a CDN, and a policy permissive enough for them
protects nothing:

```bash
HTTP__CONTENT_SECURITY_POLICY="default-src 'none'; frame-ancestors 'none'"
```

`py_common.http.middleware.API_CONTENT_SECURITY_POLICY` holds that value if you
would rather set it from code.

`API_CONTENT_SECURITY_POLICY` is `default-src 'none'; frame-ancestors 'none'`.
If you serve interactive docs in production, exclude their path or widen the
policy to permit their CDN.

## Response compression

Off unless asked for. `HTTP__GZIP_MIN_SIZE=500` installs Starlette's
`GZipMiddleware`; unset, nothing is installed and responses go out exactly as
they did before. Compression changes the bytes on the wire for every endpoint at
once, which is not something a library should switch on for its consumers during
an upgrade.

It is Starlette's implementation rather than one of ours — it already excludes
`text/event-stream` and pre-compressed media types (images, video, zip), sets
`Vary: Accept-Encoding`, and moves payloads over 128 KiB onto a worker thread so
a large response cannot stall the event loop.

What this library decides is *where it sits*: inside the metrics and request
context layers, outside the timeout and idempotency ones.

- **Outside idempotency** is the one that would bite. `IdempotencyMiddleware`
  stores a response and replays it for a repeated key; a compressed body in that
  store would be replayed byte-for-byte to a client that never sent
  `Accept-Encoding: gzip` and cannot decode it. The store holds the plain body
  and each request is compressed on its own terms.
- **Inside metrics and the access log**, so the time compression costs appears
  in `http.server.request.duration` and `duration_ms` rather than hiding outside
  the numbers you alert on.
- **Outside the timeout**, because the deadline is a ceiling on the handler, not
  on serialising what it returned.

Two things worth checking before switching it on:

- **Your ingress may already do it.** nginx, Envoy and ALB all compress on the
  way out. Enabling it here as well spends CPU on work that gets thrown away.
- **BREACH.** Compressing a response that mixes a secret (a CSRF token, an API
  key) with attacker-influenced reflected input lets the compressed size leak
  the secret. That is a reason to leave compression off for those specific
  endpoints, not a reason to avoid it everywhere.

## Rate limiting

```python
from py_common.cache import RedisRateLimiter, RedisSlidingWindowRateLimiter
from py_common.http.middleware.rate_limit import build_rate_limit_dep

rate_limited = build_rate_limit_dep(RedisRateLimiter(redis), "10/second")


@router.post("/login", dependencies=[Depends(rate_limited)])
async def login(): ...
```

Rates accept `"100/minute"`, `"10/15seconds"`, `"100 per 2 minutes"`, `"5/s"`, or explicit `times=`/`seconds=`. Every response carries `X-RateLimit-Limit` / `-Remaining` / `-Reset`; 429s add `Retry-After`.

| Limiter | Trade-off |
|---|---|
| `RedisRateLimiter` | Fixed window — one counter per key, cheapest. Allows up to `2 × times` across a window boundary. |
| `RedisSlidingWindowRateLimiter` | Sliding window log — no boundary burst, at one sorted-set entry per allowed request. Scores come from Redis `TIME`, so skewed instance clocks cannot corrupt a shared window. |
| `InMemoryRateLimiter` | Per-process, for dev and tests. Bounded LRU (`max_keys`). |

Both Redis limiters **fail open**: if Redis is unreachable the request is allowed, a warning is logged, and `RateLimitResult.degraded` is set so degraded traffic stays visible in metrics rather than looking like traffic that genuinely passed. Pass `fail_open=False` where exceeding the limit is worse than rejecting traffic (payment retries, SMS sending).

Rate limits are only per-caller if the client IP is resolved correctly — see [Deploying behind a proxy](#deploying-behind-a-proxy).

## Idempotency keys

A client whose connection drops after the server committed, but before the
response arrived, cannot tell "the order was created" from "the order was not
created". Its only safe options are to give up or to retry — and retrying
without this creates a second order.

```python
apply_standard_middleware(app, settings, redis=redis)
```

Clients then send `Idempotency-Key: <uuid>` on `POST`/`PATCH`/`DELETE`. A repeat
with the same key replays the first response with `Idempotent-Replay: true`,
without running the handler again.

**A key is scoped to `caller + method + path + key`.** The caller is part of it
because keys are chosen by clients, and two clients will eventually pick the
same one — without scoping, the second would be handed the first's response,
which is a data leak rather than a collision.

**The body is fingerprinted.** Reusing a key with different content returns 409
rather than the first response, because silently discarding the second request
is worse than refusing it.

**5xx responses are not stored.** An idempotency record for a server error would
make that failure permanent for the key: every retry would replay the 500 instead
of getting the second chance the client is asking for.

**It fails closed** when Redis is unreachable — unlike the rate limiter and cache,
which fail open. Those degrade a convenience; this one degrades the guarantee it
exists to provide, and the damage is a duplicate payment rather than a slow page.
Serving 503 is also safe here in a way it is not elsewhere: the client is holding
a key, so it can retry the moment Redis returns. `fail_open=True` where a
duplicate is cheaper than a rejection.

The header is not mandatory — requiring it would break every existing client the
day it is switched on. A service that wants it enforced can check for it in a
dependency.

## Request body limits

A JSON endpoint with no limit buffers whatever it is sent. `json.loads` on a
gigabyte allocates several more, so **one request from one client** can take the
process down — no volume required, which is what separates this from rate
limiting.

```bash
HTTP__MAX_BODY_BYTES=1048576   # 1 MiB
```

Oversized requests get Problem Details:

```json
{"type": "/problems/payload-too-large", "title": "Content Too Large",
 "status": 413, "error_code": 11, "request_id": "…"}
```

Two checks, because either alone is insufficient:

- **`Content-Length`**, when present, is rejected before a byte of body is read.
  The cheap path, and it covers ordinary clients.
- **The streamed bytes are counted anyway.** `Content-Length` is optional under
  chunked transfer encoding and is in any case a claim by the caller — a limit
  that trusts it stops honest clients and nobody else.

For endpoints that legitimately take large bodies — file upload, bulk import —
exempt those paths rather than raising the global limit, which would hand every
other endpoint the same allowance:

```python
app.add_middleware(BodySizeLimitMiddleware, max_bytes=..., exclude_paths=["/upload"])
```

Off by default: a service already accepting large uploads would start rejecting
them on upgrade.

## Request timeouts

A handler blocked on an upstream that never answers holds its connection, its
database session and its worker slot indefinitely. Enough of them and the
service stops serving anything while every health check still passes — the
process is fine, it is just entirely occupied.

```bash
HTTP__TIMEOUT_SECONDS=15
```

On expiry the handler is **cancelled**, not merely abandoned, and the client
gets Problem Details:

```json
{"type": "/problems/timeout", "title": "Gateway Timeout", "status": 504,
 "error_code": 10, "request_id": "…"}
```

Answering 504 while the work continued would leave the session checked out and
the upstream call in flight — the same leak, minus the visibility.

**The clock covers time-to-first-byte, not the whole response.** Once the
handler produces a status line the deadline is lifted and the body streams for
as long as it needs, so server-sent events, large downloads and streamed
exports are unaffected. A wall-clock limit on the complete response would kill
exactly the endpoints that legitimately run long.

Set it **below** whatever your ingress uses. Then the timeout that fires is the
one that can explain itself: this one returns Problem Details with a request ID
that appears in your logs, while a proxy timeout returns the proxy's error page
and leaves the handler running.

Probe and metrics paths are excluded by default (`exclude_paths`) — probes carry
their own timeouts, and a readiness check racing a middleware timeout produces
two answers to one question.

Off by default: the right ceiling depends on what the service does, and one set
too low turns working slow endpoints into errors.
