"""Composable FastAPI lifespan with ordered startup and safe rollback."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import AbstractAsyncContextManager, AsyncExitStack, asynccontextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from py_common.logging import get_logger

if TYPE_CHECKING:
    from fastapi import FastAPI

    from py_common.runtime.grpc import GrpcServer

logger = get_logger(__name__)

StartupFn = Callable[[], Awaitable[None]]
ShutdownFn = Callable[[], Awaitable[None]]


@dataclass(slots=True)
class LifespanResource:
    """One infrastructure resource with async startup/shutdown hooks."""

    name: str
    startup: StartupFn
    shutdown: ShutdownFn | None = None

    @classmethod
    def from_context[T](
        cls,
        name: str,
        factory: Callable[[], AbstractAsyncContextManager[T]],
        *,
        on_enter: Callable[[T], None] | None = None,
    ) -> LifespanResource:
        """A resource that is an async context manager: entered at startup, exited at shutdown.

        ``on_enter`` receives what the context manager yields (to put it on
        ``app.state``, say). If it raises, the context manager is exited before the error
        propagates: :func:`build_lifespan` only shuts down resources whose startup
        returned, so a half-started one would otherwise leak its pool or connection.
        Each startup enters a fresh context, so the lifespan can run more than once.
        """
        stack: AsyncExitStack | None = None

        async def startup() -> None:
            nonlocal stack
            opened = AsyncExitStack()
            value = await opened.enter_async_context(factory())
            try:
                if on_enter is not None:
                    on_enter(value)
            except BaseException as exc:
                await opened.__aexit__(type(exc), exc, exc.__traceback__)
                raise
            stack = opened

        async def shutdown() -> None:
            nonlocal stack
            opened, stack = stack, None
            if opened is not None:
                await opened.aclose()

        return cls(name=name, startup=startup, shutdown=shutdown)


def build_lifespan(
    resources: Sequence[LifespanResource],
    *,
    grpc_server: GrpcServer | None = None,
) -> Callable[[FastAPI], AbstractAsyncContextManager[None]]:
    """Build a FastAPI lifespan that starts resources in order and unwinds on failure/shutdown."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        from py_common.telemetry import flush_telemetry

        started: list[LifespanResource] = []
        grpc_started = False

        try:
            for resource in resources:
                logger.info("resource_starting", name=resource.name)
                await resource.startup()
                started.append(resource)
                logger.info("resource_started", name=resource.name)

            if grpc_server is not None:
                await grpc_server.start()
                grpc_started = True
                app.state.grpc_server = grpc_server

            yield
        except Exception:
            logger.exception("lifespan_startup_failed")
            raise
        finally:
            if grpc_started and grpc_server is not None:
                try:
                    await grpc_server.stop()
                except Exception:
                    logger.exception("grpc_server_stop_failed")

            for resource in reversed(started):
                if resource.shutdown is None:
                    continue
                try:
                    logger.info("resource_stopping", name=resource.name)
                    await resource.shutdown()
                    logger.info("resource_stopped", name=resource.name)
                except Exception:
                    logger.exception("resource_stop_failed", name=resource.name)

            # Last, so the spans of the shutdown itself are sent too. uvicorn dies by the
            # signal it was sent, so nothing after the lifespan would send them.
            await asyncio.to_thread(flush_telemetry)

    return lifespan
