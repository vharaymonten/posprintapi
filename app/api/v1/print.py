import asyncio
import functools
import uuid
from typing import Dict, List, Tuple

import anyio.to_thread
from fastapi import APIRouter, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.print_log import log_print_failure
from app.core.print_queue import PrintJob, QueueFullError, get_dispatcher
from app.core.print_retry import FAILED, NOT_PRINTED, PRINTED, get_scheduler
from app.schemas.print_job import (
    BatchJobResult,
    BatchPrintRequest,
    BatchPrintResponse,
    InitiatePrintRequest,
    InitiatePrintResponse,
)
from app.services.print_service import (
    PreparedBatchJob,
    print_service,
    PrintInputError,
    PrinterFailureError,
)

router = APIRouter()

RETRYING = "retrying"


async def _await_delivery(job: PrintJob, label: str) -> Tuple[str, str]:
    """Wait for a queued job and say truthfully what happened to it.

    Returns ``(state, message)`` where state is one of:

    * ``printed``     - the printer accepted the bytes.
    * ``not_printed`` - the job was still queued when the wait budget ran out
      and was dropped, so it is guaranteed not to reach the printer and the
      caller may retry without risking a duplicate slip.
    * ``failed``      - the job started sending and the printer rejected it or
      was unreachable. The slip may be partial, so a retry can duplicate.
    """
    try:
        delivered = await asyncio.wait_for(
            asyncio.shield(job.future), timeout=settings.print_wait_timeout_seconds
        )
    except asyncio.TimeoutError:
        if job.try_abandon():
            return NOT_PRINTED, (
                f"Timed out after {settings.print_wait_timeout_seconds}s waiting for "
                f"printer {label}; job {job.job_id} was dropped and did not print."
            )
        # Already on the wire. Waiting out the socket timeouts keeps the response
        # truthful rather than reporting a failure for a receipt that printed.
        try:
            delivered = await job.future
        except Exception as e:  # noqa: BLE001 - reported as a printer failure
            return FAILED, str(e)

    if not delivered:
        return FAILED, "Failed to send data to printer."
    return PRINTED, ""


@router.post("/initiate-print", response_model=InitiatePrintResponse)
async def initiate_print(body: InitiatePrintRequest) -> InitiatePrintResponse:
    """
    Render a template with the given metadata and optionally send to a printer.
    Template name is the Jinja2 template file name (e.g. 'receipt.txt'); a name
    without an extension is resolved as '.html'.
    If no printer is specified, the rendered output is returned for preview.

    A printer accepts one connection at a time, so jobs are queued per physical
    device (host:port) and delivered by a single serialized worker. The request
    waits up to ``print_wait_timeout_seconds`` for its receipt, so a 200 still
    means the bytes reached the printer.

    Returns 400 when the input cannot be rendered (bad template, unknown printer,
    or malformed content), 500 when the printer rejected the job, and 503 with
    Retry-After when the printer's backlog is full or the job did not reach the
    printer within the wait budget.
    """
    # Render off the event loop: Jinja2 plus any logo rasterization is CPU work.
    # Doing it before enqueueing means malformed requests fail fast with a 400
    # instead of occupying a queue slot behind real jobs.
    try:
        job_id, printer, rendered_bytes, preview = await anyio.to_thread.run_sync(
            functools.partial(
                print_service.prepare_print,
                body.template_name,
                body.metadata,
                printer_id=body.printer_id,
                printer_code=body.printer_code,
            )
        )
    except PrintInputError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if printer is None:
        return InitiatePrintResponse(
            success=True,
            message="Rendered successfully; no printer specified.",
            job_id=job_id,
            html_preview=preview,
            printer_id=None,
        )

    job = PrintJob(
        job_id=job_id,
        printer_key=print_service.device_key(printer),
        send=functools.partial(
            print_service.send_to_printer,
            printer,
            rendered_bytes,
            job_id=job_id,
            template_name=body.template_name,
            metadata=body.metadata,
        ),
    )

    dispatcher = get_dispatcher()
    try:
        await dispatcher.submit(job)
    except QueueFullError as e:
        # Must go on the exception: headers set on the injected Response are
        # discarded once an HTTPException unwinds the handler.
        raise HTTPException(status_code=503, detail=str(e), headers={"Retry-After": "1"})

    state, message = await _await_delivery(job, printer.name)
    if state == NOT_PRINTED:
        raise HTTPException(status_code=503, detail=message, headers={"Retry-After": "1"})
    if state == FAILED:
        raise HTTPException(status_code=500, detail=message)

    return InitiatePrintResponse(
        success=True,
        message="Print job sent to printer.",
        job_id=job_id,
        html_preview=None,
        printer_id=printer.id,
    )


def _jobs_metadata(members: List[PreparedBatchJob]) -> dict:
    return {
        "jobs": [
            {
                "job_id": m.job_id,
                "ref": m.ref,
                "template_name": m.template_name,
                "printer_code": m.printer.printer_code,
                "tickets": m.tickets,
            }
            for m in members
        ]
    }


def _build_delivery(device: str, members: List[PreparedBatchJob]) -> PrintJob:
    """One delivery for every job that lands on *device*, joined in request order."""
    printer = members[0].printer
    delivery_id = str(uuid.uuid4())
    return PrintJob(
        job_id=delivery_id,
        printer_key=device,
        send=functools.partial(
            print_service.send_buffer,
            printer,
            b"".join(m.buffer for m in members),
            job_id=delivery_id,
            template_name=",".join(sorted({m.template_name for m in members})),
            metadata=_jobs_metadata(members),
        ),
    )


def _soft_retry(device: str, members: List[PreparedBatchJob], reason: str) -> Tuple[str, str]:
    """Hand jobs that never reached the printer to the background retry.

    Returns ``(retrying, note)`` when the API took them over, or
    ``(not_printed, reason)`` when it could not (retry off, or too many
    waiting) so the caller keeps its own retry loop.
    """
    printer = members[0].printer

    async def attempt() -> Tuple[str, str]:
        delivery = _build_delivery(device, members)
        try:
            await get_dispatcher().submit(delivery)
        except QueueFullError as e:
            return NOT_PRINTED, str(e)
        return await _await_delivery(delivery, printer.name)

    def give_up(event: str, detail: str) -> None:
        log_print_failure(
            event,
            "printer_failure",
            job_id=members[0].job_id,
            template_name=",".join(sorted({m.template_name for m in members})),
            printer=printer,
            error=detail,
            metadata=_jobs_metadata(members),
            batch_job_ids=[m.job_id for m in members],
        )

    delays = get_scheduler().try_schedule(attempt, give_up, label=f"{device}:{members[0].job_id}")
    if delays is None:
        return NOT_PRINTED, reason
    return RETRYING, (
        f"Printer {printer.name} is busy; the job did not print yet and will be retried "
        f"automatically up to {len(delays)} times over about {sum(delays):g}s. Do not resend it."
    )


@router.post("/initiate-print-batch", response_model=BatchPrintResponse)
async def initiate_print_batch(body: BatchPrintRequest):
    """
    Print many slips in one request.

    Each job is one template for one printer with a list of ``tickets`` (one
    metadata object per slip). Every ticket is rendered with Jinja2 and the
    rendered frames are joined, so a job costs one delivery instead of one per
    slip. Jobs that land on the same physical device are joined further and go
    out on a single TCP connection, in request order. Each ticket still comes
    out as its own slip: the bytes are identical to sending them one by one.

    The request is validated whole before anything is sent: a bad template or
    unknown printer answers 400 and nothing prints.

    Delivery is reported per job in ``results[].status``:

    * ``printed``     - the printer accepted every ticket.
    * ``retrying``    - dropped before reaching the printer (backlog full, or it
      waited too long); the API is resending it in the background. The caller
      must not resend it.
    * ``not_printed`` - dropped and the API could not take it over; guaranteed
      unprinted, so the caller may retry just those.
    * ``failed``      - the printer rejected or lost the job; slips may be
      partial, so it is never resent automatically.
    * ``preview``     - no printer was requested.

    HTTP status: 200 when every job printed, 500 when any job failed, 503 with
    Retry-After when jobs are ``not_printed``, and 202 when the only open items
    are ``retrying``.
    """
    try:
        prepared: List[PreparedBatchJob] = await anyio.to_thread.run_sync(
            functools.partial(print_service.prepare_batch, body.jobs)
        )
    except PrintInputError as e:
        raise HTTPException(status_code=400, detail=str(e))

    results: Dict[int, BatchJobResult] = {}

    def result_for(job: PreparedBatchJob, status: str, message: str = "") -> BatchJobResult:
        return BatchJobResult(
            index=job.index,
            ref=job.ref,
            job_id=job.job_id,
            template_name=job.template_name,
            tickets=job.ticket_count,
            printer_id=job.printer.id if job.printer else None,
            printer_code=job.printer.printer_code if job.printer else None,
            status=status,
            message=message,
            html_preview=job.preview,
        )

    # One delivery per physical device, jobs kept in request order.
    groups: Dict[str, List[PreparedBatchJob]] = {}
    for job in prepared:
        if job.printer is None:
            results[job.index] = result_for(job, "preview", "Rendered successfully; no printer specified.")
            continue
        groups.setdefault(print_service.device_key(job.printer), []).append(job)

    dispatcher = get_dispatcher()
    queued: List[Tuple[PrintJob, str, List[PreparedBatchJob]]] = []
    dropped: List[Tuple[str, List[PreparedBatchJob], str]] = []
    for device, members in groups.items():
        delivery = _build_delivery(device, members)
        try:
            await dispatcher.submit(delivery)
        except QueueFullError as e:
            log_print_failure(
                "queue_full",
                "printer_failure",
                job_id=delivery.job_id,
                printer=members[0].printer,
                error=str(e),
                batch_job_ids=[m.job_id for m in members],
            )
            dropped.append((device, members, str(e)))
            continue
        queued.append((delivery, device, members))

    # All devices drain in parallel, so the waits overlap too.
    outcomes = await asyncio.gather(
        *(_await_delivery(delivery, members[0].printer.name) for delivery, _, members in queued)
    )
    for (delivery, device, members), (state, message) in zip(queued, outcomes):
        if state == NOT_PRINTED:
            dropped.append((device, members, message))
            continue
        for m in members:
            results[m.index] = result_for(m, state, message)

    # Dropped jobs never reached a printer, so the API can safely resend them.
    for device, members, reason in dropped:
        status, note = _soft_retry(device, members, reason)
        for m in members:
            results[m.index] = result_for(m, status, note)

    ordered = [results[i] for i in sorted(results)]
    failed = [r for r in ordered if r.status == FAILED]
    not_printed = [r for r in ordered if r.status == NOT_PRINTED]
    retrying = [r for r in ordered if r.status == RETRYING]

    if failed:
        summary = f"{len(failed)} of {len(ordered)} jobs failed to print."
        status_code, headers = 500, None
    elif not_printed:
        summary = f"{len(not_printed)} of {len(ordered)} jobs were not printed; retry those."
        status_code, headers = 503, {"Retry-After": "1"}
    elif retrying:
        summary = f"{len(retrying)} of {len(ordered)} jobs are being retried automatically."
        status_code, headers = 202, None
    else:
        summary = "All jobs sent to printers."
        status_code, headers = 200, None

    # 202 means the API has taken responsibility for the open jobs.
    payload = BatchPrintResponse(success=status_code in (200, 202), message=summary, results=ordered)
    if status_code == 200:
        return payload
    return JSONResponse(status_code=status_code, content=jsonable_encoder(payload), headers=headers)


@router.get("/print-queue")
def print_queue_stats() -> dict:
    """Per-device backlog depth (keyed host:port), for monitoring saturation before it bites."""
    return get_dispatcher().stats()
