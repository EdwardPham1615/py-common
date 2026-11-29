# `py_common.worker`

Celery workers running this library's async code.

Part of [py-common](../../../README.md).

## Celery workers

The `worker` extra runs this library's async code (persistence, storage, cache) from Celery tasks, which are synchronous. One event loop per worker process, one unit of work per task, retries, a dead-letter list, and a lock so a scheduled run and a manual one never overlap.

```python
from py_common.worker import Worker, WorkerRuntime


class Runtime(WorkerRuntime):  # add the service's own clients
    def __init__(self, settings):
        super().__init__(settings)
        self.storage = ObjectStorageClient(settings.storage)

    async def aclose(self):
        await self.storage.close()
        await super().aclose()


worker = Worker(
    "orders",
    settings,
    runtime_factory=Runtime,
    include=["orders.tasks"],
    task_routes={"slow.*": {"queue": "slow"}},
    beat_schedule={...},
)


@worker.task("orders.sync", lock=True)  # lock=True: never two at once
async def sync(runtime: Runtime, order_id: str) -> None:
    async with runtime.uow() as uow:  # one per task, like one per request
        ...
```

`settings` declares `worker: WorkerSettings` (`WORKER__BROKER_URL`, `WORKER__MAX_RETRIES`, …; a subclass is fine, for a different default timezone say) and `redis: RedisSettings`; a `postgres: DatabaseSettings` gives the runtime an engine, and an `otel: OtelSettings` switches tracing on. Start it with `celery -A orders.app:worker.celery worker`, and `beat` with the same `-A`.

**Every task must be safe to run twice.** Acknowledgement is late, so a task running in a killed worker goes back on the queue. The cheap way to get there is to pass an *id* and re-read current state, not to pass data.

What `Worker` does so you do not have to find out in production:

- **Nothing async at import.** Creating the app connects to nothing, so an API process can import it just to *send* tasks. The runtime — loop, Redis, engine — is built on the first task in each process, after any fork; async connections cannot cross one.
- **macOS pool children are spawned, not forked,** and a spawned child lacks the trace setup Celery's main process did, so every task failed before its own code ran (`not enough values to unpack`). `FORKED_BY_MULTIPROCESSING` is set for you.
- **Logging is this library's,** installed through Celery's `setup_logging` signal in the main process and every child. That signal also stops Celery redirecting a child's `sys.stdout`, which swallowed every record after the first task. Task name, id and retry count ride on each line as `task.name`, `task.id`, `task.retries`.
- **Tracing starts in each child** (`worker_process_init`) and in beat, and flushes as the process stops. A task's span is a child of the span that sent it.
- **A task that runs out of retries is dead-lettered** to a Redis list (`WORKER__DEAD_LETTER_KEY`): name, args, error, time. `list_dead_letters(redis, key)` reads it; `requeue_dead_letters(worker.celery, redis, key)` sends them again.

- **Beat has a name of its own.** Spans and log lines from beat carry `service.name` `<app_name>-beat` (`Worker(..., beat_service_name=...)` to change it), the pool's `<app_name>-worker`. Celery sets logging up before it announces beat, so the first few lines (the banner, `beat: Starting...`) still carry the worker name.
- **Every pool process gets its own snowflake worker id,** when `settings` declares `snowflake` (below).
- **A start-up check that actually stops the process.** `Worker(..., startup_check=check_runtime_settings)` runs `check(settings)` in the worker's main process before the pool starts, and in beat before it schedules anything. If it raises, the worker logs `worker_startup_check_failed` and exits with `refusing to start: <message>`, status 1.

  Do not hook `worker_init` yourself with a check that raises: Celery's `Signal.send` catches any `Exception` a receiver raises, logs it, and lets the worker start anyway. `startup_check` turns the failure into `SystemExit`, the one thing that gets through. The message goes to the log and stderr, so name the setting in it, never its value. It does not run in pool children (the main process already checked), in eager mode, or in an API process that imports the worker only to send tasks; call the check yourself there. With `worker -B` it runs twice, once for the worker and once for beat, so keep it cheap and free of side effects.
- **Nothing but JSON on the output** (with `json_logs=True`, the default). Celery hands every spawned pool child its own text log format through `_MP_FORK_LOG*` environment variables, so a child logged `child process … calling self.run()` in plain text before it had this library's logging; the worker drops those variables before the pool starts. The shutdown notices Celery prints from its signal handlers (`worker: Warm shutdown (MainProcess)`) are written as ECS lines instead, built by hand and written with `os.write` as Celery does, because going through logging inside a signal handler can deadlock. Run `celery --quiet worker` to drop the start-up banner too.

### Snowflake ids in a worker

A prefork pool runs several processes from one settings object, so one `SNOWFLAKE__WORKER_ID` for all of them would hand every process the same id, and two issuing an id in the same millisecond issue the *same* id. `Worker` therefore calls `configure_snowflake` in each pool process with **`snowflake.worker_id` + the process's index in the pool** (0, 1, … ; the solo pool and eager mode are 0). `SNOWFLAKE__WORKER_ID` of a worker is the first id of a **range** as wide as the pool — `--concurrency`, or the `max` of `--autoscale` — and the API and any other worker must keep out of it:

| Process | `SNOWFLAKE__WORKER_ID` | Ids used |
|---|---|---|
| API | 0 | 0 |
| worker, `--concurrency=8` | 1 | 1 … 8 |
| second worker, `--concurrency=4` | 9 | 9 … 12 |

billiard gives a replacement process the lowest free index, so a recycled child (`--max-tasks-per-child`) takes over its predecessor's id and two live processes never share one. Nothing here checks that two *services* stay out of each other's range; that is yours to lay out. If `base + index` would pass 1023, the child logs `snowflake_worker_id_out_of_range` and cannot make ids at all (Celery logs an exception from a start-up signal and carries on, so the child stays up but its first `new_snowflake_id()` raises); the main process logs `snowflake_worker_id_range_too_wide` at start-up when it can see the pool will not fit.

If your `Runtime` already calls `configure_snowflake`, **remove that call**, or leave it: it runs after `Worker`'s and wins. Pass `Worker(..., configure_snowflake=False)` to make the worker leave ids alone entirely.

kombu 5.7.0 is the floor because earlier releases died on the first lost Redis connection when paired with redis-py 7+ (`disconnect() got an unexpected keyword argument 'error'`); it also admits redis < 9, so the cache extra's redis no longer has to be held back for Celery.
