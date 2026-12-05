"""Soft retry for print jobs that never reached a printer.

A job is dropped without being sent when its printer's backlog is full or the
job waited past the caller's budget behind slower work. Those jobs are
guaranteed unprinted, so resending them cannot duplicate a slip. Rather than
bouncing them back to the POS to retry, the batch endpoint hands them to this
scheduler, answers right away, and the scheduler resends in the background
with growing delays.

Only jobs that never reached the wire are retried. A job that started sending
and failed may have printed part of a slip, so it is reported once and never
resent here.

Retries live in memory: a restart drops the ones still waiting (each is logged
as ``soft_retry_cancelled``). The number of waiting jobs is capped so a dead
printer cannot grow memory without bound; past the cap the caller gets the old
``not_printed`` answer and keeps its own retry loop.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable, List, Optional, Set, Tuple

from app.core.config import settings

PRINTED = "printed"
NOT_PRINTED = "not_printed"
FAILED = "failed"

#: One delivery attempt: returns (state, message) like ``_await_delivery``.
Attempt = Callable[[], Awaitable[Tuple[str, str]]]
#: Called once when the scheduler stops trying: (event, detail).
GiveUp = Callable[[str, str], None]

log = logging.getLogger("printerapi.retry")


def configured_delays() -> List[float]:
    """Seconds to wait before each retry, from ``print_soft_retry_delays``.

    ``"5,15,45"`` means three retries, the first 5s after the drop. Blank or
    unparsable entries are skipped, so an empty value turns soft retry off.
    """
    delays: List[float] = []
    for part in str(settings.print_soft_retry_delays).split(","):
        part = part.strip()
        if not part:
            continue
        try:
            value = float(part)
        except ValueError:
            continue
        if value >= 0:
            delays.append(value)
    return delays


class SoftRetryScheduler:
    def __init__(self) -> None:
        self._tasks: Set[asyncio.Task] = set()
        self._closed = False

    @property
    def pending(self) -> int:
        return len(self._tasks)

    def try_schedule(self, attempt: Attempt, on_give_up: GiveUp, *, label: str) -> Optional[List[float]]:
        """Retry *attempt* in the background.

        Returns the delays that will be used, or ``None`` when soft retry is
        off, shutting down, or already holding the maximum number of jobs. The
        caller then reports the job as plain ``not_printed``.
        """
        delays = configured_delays()
        if self._closed or not settings.print_soft_retry_enabled or not delays:
            return None
        if self.pending >= settings.print_soft_retry_max_pending:
            return None
        task = asyncio.create_task(
            self._run(attempt, delays, on_give_up, label), name=f"soft-retry:{label}"
        )
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return delays

    async def _run(self, attempt: Attempt, delays: List[float], on_give_up: GiveUp, label: str) -> None:
        try:
            for number, delay in enumerate(delays, start=1):
                await asyncio.sleep(delay)
                state, message = await attempt()
                if state == PRINTED:
                    log.info("soft retry printed %s on retry %d of %d", label, number, len(delays))
                    return
                if state == FAILED:
                    # It reached the printer and failed: the slip may be partial.
                    on_give_up("soft_retry_failed", message)
                    return
            on_give_up(
                "soft_retry_exhausted",
                f"Not printed after {len(delays)} retries over {sum(delays):g}s of waiting.",
            )
        except asyncio.CancelledError:
            on_give_up("soft_retry_cancelled", "Service stopped before the retry finished.")
            raise
        except Exception as exc:  # noqa: BLE001 - a retry task must never die silently
            on_give_up("soft_retry_error", f"{type(exc).__name__}: {exc}")

    async def aclose(self) -> None:
        """Stop accepting retries and cancel the ones still waiting."""
        self._closed = True
        tasks = list(self._tasks)
        for task in tasks:
            task.cancel()
        for task in tasks:
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass


scheduler: Optional[SoftRetryScheduler] = None


def get_scheduler() -> SoftRetryScheduler:
    """Return the process scheduler, creating it on first use.

    The lifespan handler builds and closes it; lazy creation keeps the print
    path working for callers that mount the app without running lifespan.
    """
    global scheduler
    if scheduler is None:
        scheduler = SoftRetryScheduler()
    return scheduler
