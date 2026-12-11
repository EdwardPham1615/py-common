# `py_common.telemetry`

OpenTelemetry tracing and metrics.

Part of [py-common](../../../README.md).

## Tracing

`setup_telemetry(app, ...)` builds the tracer provider, exports spans over OTLP gRPC, and instruments FastAPI, httpx, Redis, pymongo and Celery. A process with no web app — a Celery worker, a beat scheduler, a script — calls the part that does not need one:

```python
from py_common.telemetry import setup_tracing, shutdown_tracing

setup_tracing(service_name="orders-worker", otlp_endpoint=settings.otel.exporter_otlp_endpoint)
...
shutdown_tracing()  # flushes buffered spans as the process stops
```

`instrument=("httpx", "redis")` narrows which client libraries are traced (default: all four; a library that is not installed is skipped, a misspelt name raises). SQLAlchemy takes an engine, so it stays a separate `instrument_sqlalchemy(engine)`, called once for each engine.

**FastAPI's built-in OpenTelemetry (0.142+).** `OTEL__FASTAPI_NATIVE`, on by default, lets FastAPI trace itself instead of `FastAPIInstrumentor`; it adds spans for dependency resolution, the endpoint and serialisation. Pass the setting to **both** places, which must agree:

```python
app = create_base_app(title=..., version=..., fastapi_native=settings.otel.fastapi_native)
setup_telemetry(app, service_name=..., fastapi_native=settings.otel.fastapi_native)
```

`create_base_app` builds the app with the built-in **metrics off** and probe paths excluded, because the built-in records `http.server.request.duration` and `http.server.active_requests` — the same two instruments `MetricsMiddleware` records — and leaving it on counts every request twice (`setup_telemetry` logs a warning when it finds an app built otherwise). Never both layers: FastAPI itself steps aside when `FastAPIInstrumentor` is present. On a FastAPI older than 0.142 the option falls back to the instrumentor and logs it.

**Secrets are scrubbed before spans leave the process.** Instrumentors record whatever they are handed, and the httpx and FastAPI ones hand over the whole URL — `?key=…`, `?token=…`, a presigned S3 signature. `setup_tracing` exports through a wrapper that replaces the value of credential-named query parameters (`key`, `token`, `code`, `state`, `password`, `signature`, `X-Amz-Signature`, `X-Amz-Credential`, `X-Amz-Security-Token`; exact names, any case) with `REDACTED`, and blanks `Authorization` / `Cookie` headers if an instrumentor captures them. Add your own names with `OTEL__REDACT_QUERY_PARAMS` (pass `settings.otel.redact_query_params` as `redact_query_params=`). Exception messages and other free text in span events are not touched. Redis spans need no help: the instrumentor already records `SET ? ? ?`, and a test pins that.

**Call `setup_tracing` in the process that does the work.** Under spawn — what macOS uses for Celery pool children — a child is a fresh interpreter and inherits no provider, so a worker calls it from `worker_process_init`, which runs in every child on every platform. Under fork a provider built earlier also exports on current SDKs (measured on 1.45: the batch processor re-creates its thread in the child), but that is the SDK's doing and not worth relying on.

## Metrics

`setup_telemetry` installs a `MeterProvider` alongside the tracer and pushes metrics to the same OTLP endpoint. Traces let you debug one request; metrics are what you alert on. Two RED instruments come for free:

| Instrument | Attributes |
|---|---|
| `http.server.request.duration` (histogram, `s`) | `http.request.method`, `http.response.status_code`, `http.route`, `error.type` |
| `http.server.active_requests` (up-down counter) | `http.request.method` |
| `rpc.server.duration` (histogram, `ms`) | `rpc.system`, `rpc.service`, `rpc.method`, `rpc.grpc.status_code`, `error.type` |

HTTP metrics come from `MetricsMiddleware` (on by default in `apply_standard_middleware`, disable with `metrics=False`); gRPC metrics from `MetricsServerInterceptor` (`GrpcServer(use_metrics_interceptor=False)` to disable). Both label by the **route template** and a bounded method set — never the raw path or verb, which are caller-controlled and would let anyone mint unbounded time series in your metrics backend. Requests that match no route carry no `http.route` at all rather than their path. Probe traffic (`/health`, `/live`, `/ready`) and `/metrics` are excluded so they do not dominate the request rate.

The instruments are created from the OTel **API**, so they are no-ops with no measurable cost until a provider exists — a service that exports nothing pays nothing for leaving them on.

To be scraped instead of pushed:

```python
from py_common.telemetry import build_metrics_router, setup_telemetry

setup_telemetry(app, service_name=..., prometheus_metrics=True)
app.include_router(build_metrics_router())  # GET /metrics
```

Workers, gRPC servers and CLIs have no FastAPI app; they call `setup_metrics(service_name=...)` directly, and `shutdown_telemetry()` on shutdown — it flushes both providers, and the unflushed window is exactly the one where a crashing pod's metrics matter most. A service whose lifespan comes from `build_lifespan` does not need to: it calls `flush_telemetry()` last, which gives up after 5 seconds if the collector is down.
