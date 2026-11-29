# `py_common.logging`

ECS JSON logs through `structlog` and `ecs-logging`, correlated with requests and traces.

Part of [py-common](../../../README.md).

## Correlation IDs

Every HTTP request gets an `X-Request-ID` (generated or propagated). It is:

- echoed in the response header
- bound into structlog contextvars (every log line)
- set as span attribute `http.request.id`
- forwarded on outbound HTTP via `create_http_client` — including the `client_credentials` token fetch and the OIDC discovery call in `security`, which use the same factory
- forwarded on outbound gRPC (all four RPC shapes) by `request_id_client_interceptors` / read on inbound by `RequestIdServerInterceptor`, which binds it for the duration of the handler (streams included) and restores the previous context afterwards

`GrpcChannelPool` and `GrpcServer` both attach OTel interceptors by default, so `traceparent` flows in *and* out — pass `use_otel_interceptor=False` to either if you instrument gRPC yourself.

`trace_id` (W3C `traceparent`, automatic via OTel instrumentation) is the primary distributed correlation ID; `X-Request-ID` is the human-friendly complement for clients and log grep.

## Log fields

`setup_logging(json_logs=True)` (the default) emits ECS field names, so a stock ECS index template maps every line with no per-service configuration:

| Field | From |
|---|---|
| `@timestamp` | stamped when the event happens, not when it is rendered |
| `log.level` | derived by `ecs-logging` from the method name |
| `log.logger` | the logger's name |
| `message` | the event |
| `service.name`, `service.environment` | `setup_logging` arguments |
| `trace.id`, `span.id` | the active OTel span, when there is one |
| `request_id` | bound by `RequestContextMiddleware` for the request's lifetime |
| `user.id` | on the access log, from the authenticated caller (see [Route protection](../../../src/py_common/security/README.md#route-protection)) |

Anything passed as a keyword to a log call lands beside these, so keep those names out of ECS's namespaces.

`json_logs=False` swaps the renderer for the console one, which builds its prefix from `level`, `timestamp` and `logger` — different names on purpose, because `ConsoleRenderer` knows nothing about ECS and prints whatever keys it is given. Use it in a terminal; do not tie it to the environment, or a local run never shows what production emits.
