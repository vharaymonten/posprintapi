"""Batch printing and per-device dispatch, end to end over real sockets."""
import asyncio

import httpx

from tests.conftest import free_port

FIXED = {"date": "2026-12-05", "time": "10:00:00", "timestamp": "05-12-2026 10:00 AM"}


def kitchen_ticket(name, qty=1, **extra):
    return {
        "order_no": "SO-1", "table_no": "7", "customer_name": "Budi",
        "items": [{"name": name, "qty": qty}], **FIXED, **extra,
    }


def expected_frames(template, tickets):
    """What N separate sends of these tickets would have put on the wire."""
    from app.services.print_service import print_service as ps

    return b"".join(
        ps.frame_ticket(ps._rendered_to_bytes(ps.render_template(template, t))) for t in tickets
    )


def run_app(scenario):
    """Run ``scenario(client)`` against the real app with its lifespan active."""
    from app.main import app

    async def go():
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                return await scenario(client)

    return asyncio.run(go())


def batch(client, jobs):
    return client.post("/api/v1/initiate-print-batch", json={"jobs": jobs})


# --------------------------------------------------------------------------- #
# Root cause 1: aliases of one physical printer must be serialized together.
# --------------------------------------------------------------------------- #

def test_codes_sharing_a_device_never_send_in_parallel(make_printer, register, send_timeline):
    send_timeline.delay = 0.05
    device = make_printer()
    register("COLD_KITCHEN", device.port)
    register("KITCHEN_CHECKER", device.port)  # same host:port, different code

    async def scenario(client):
        codes = ["COLD_KITCHEN", "KITCHEN_CHECKER"] * 3
        return await asyncio.gather(*(
            client.post("/api/v1/initiate-print", json={
                "template_name": "kitchen.txt", "printer_code": code,
                "metadata": kitchen_ticket(f"dish {i}"),
            })
            for i, code in enumerate(codes)
        ))

    responses = run_app(scenario)

    assert [r.status_code for r in responses] == [200] * 6
    assert send_timeline.sends == 6
    assert send_timeline.overlaps() == 0, "two sends reached one physical printer at once"
    assert device.connections == 6
    assert device.data.count(b"\x1d" + b"V\x00") == 6  # six slips cut


# --------------------------------------------------------------------------- #
# Batch: one request, one connection, same bytes as separate sends.
# --------------------------------------------------------------------------- #

def test_batch_is_one_connection_and_byte_identical_to_single_sends(make_printer, register):
    hot = make_printer()
    register("HOT_KITCHEN", hot.port)
    tickets = [kitchen_ticket("Nasi Goreng", 2), kitchen_ticket("Sate Ayam"), kitchen_ticket("Soto", 3)]

    r = run_app(lambda c: batch(c, [
        {"template_name": "kitchen.txt", "printer_code": "HOT_KITCHEN", "tickets": tickets, "ref": "hot"},
    ]))

    assert r.status_code == 200, r.text
    body = r.json()
    assert body["success"] is True
    assert body["results"][0]["status"] == "printed"
    assert body["results"][0]["ref"] == "hot"
    assert body["results"][0]["tickets"] == 3
    assert hot.connections == 1
    assert hot.data == expected_frames("kitchen.txt", tickets)
    assert hot.data.count(b"\x1d" + b"V\x00") == 3  # still one slip per ticket


def test_batch_joins_jobs_for_one_device_in_request_order(make_printer, register):
    dev_a = make_printer()  # COLD_KITCHEN and KITCHEN_CHECKER live here
    dev_b = make_printer()
    register("COLD_KITCHEN", dev_a.port)
    register("KITCHEN_CHECKER", dev_a.port)
    register("BAR", dev_b.port)
    cold = [kitchen_ticket("Salad")]
    checker = [kitchen_ticket("Salad"), kitchen_ticket("Gado")]
    bar = [{"order_no": "SO-1", "table_no": "7", "customer_name": "Budi",
            "items": [{"name": "Es Teh", "qty": 2}], **FIXED}]

    r = run_app(lambda c: batch(c, [
        {"template_name": "kitchen.txt", "printer_code": "COLD_KITCHEN", "tickets": cold},
        {"template_name": "bar.txt", "printer_code": "BAR", "tickets": bar},
        {"template_name": "kitchen_checker.txt", "printer_code": "KITCHEN_CHECKER", "tickets": checker},
    ]))

    assert r.status_code == 200, r.text
    assert [x["status"] for x in r.json()["results"]] == ["printed"] * 3
    assert dev_a.connections == 1, "jobs for one device should share a connection"
    assert dev_a.data == expected_frames("kitchen.txt", cold) + expected_frames("kitchen_checker.txt", checker)
    assert dev_b.connections == 1
    assert dev_b.data == expected_frames("bar.txt", bar)


# --------------------------------------------------------------------------- #
# Validation is all-or-nothing.
# --------------------------------------------------------------------------- #

def test_bad_template_in_any_job_prints_nothing(make_printer, register):
    hot = make_printer()
    register("HOT_KITCHEN", hot.port)

    r = run_app(lambda c: batch(c, [
        {"template_name": "kitchen.txt", "printer_code": "HOT_KITCHEN", "tickets": [kitchen_ticket("A")]},
        {"template_name": "nope.txt", "printer_code": "HOT_KITCHEN", "tickets": [kitchen_ticket("B")]},
    ]))

    assert r.status_code == 400
    assert "jobs[1]" in r.json()["detail"] and "nope.txt" in r.json()["detail"]
    assert hot.connections == 0


def test_unknown_printer_code_prints_nothing(make_printer, register):
    hot = make_printer()
    register("HOT_KITCHEN", hot.port)

    r = run_app(lambda c: batch(c, [
        {"template_name": "kitchen.txt", "printer_code": "HOT_KITCHEN", "tickets": [kitchen_ticket("A")]},
        {"template_name": "kitchen.txt", "printer_code": "NO_SUCH", "tickets": [kitchen_ticket("B")]},
    ]))

    assert r.status_code == 400
    assert "NO_SUCH" in r.json()["detail"]
    assert hot.connections == 0


def test_request_limits_are_enforced(register):
    r = run_app(lambda c: batch(c, [
        {"template_name": "kitchen.txt", "printer_code": "X", "tickets": []},
    ]))
    assert r.status_code == 422
    r = run_app(lambda c: c.post("/api/v1/initiate-print-batch", json={"jobs": []}))
    assert r.status_code == 422


# --------------------------------------------------------------------------- #
# Truthful per-job outcomes.
# --------------------------------------------------------------------------- #

def test_one_dead_printer_fails_its_jobs_but_not_the_others(make_printer, register):
    bar = make_printer()
    register("BAR", bar.port)
    register("HOT_KITCHEN", free_port())  # switched off
    tickets = [kitchen_ticket("Es Teh")]

    r = run_app(lambda c: batch(c, [
        {"template_name": "bar.txt", "printer_code": "BAR", "tickets": tickets, "ref": "bar"},
        {"template_name": "kitchen.txt", "printer_code": "HOT_KITCHEN", "tickets": tickets, "ref": "hot"},
    ]))

    assert r.status_code == 500
    by_ref = {x["ref"]: x for x in r.json()["results"]}
    assert by_ref["bar"]["status"] == "printed"
    assert by_ref["hot"]["status"] == "failed"
    assert bar.data == expected_frames("bar.txt", tickets)  # the healthy printer still printed
    assert r.json()["success"] is False


def test_full_queue_marks_jobs_not_printed_with_503_and_retry_after(make_printer, register, monkeypatch):
    from app.core import print_queue
    from app.core.config import settings
    from app.core.print_queue import QueueFullError

    monkeypatch.setattr(settings, "print_soft_retry_enabled", False)  # old contract: caller retries

    hot = make_printer()
    register("HOT_KITCHEN", hot.port)

    async def scenario(client):
        async def full(job):
            raise QueueFullError("backlog full")
        monkeypatch.setattr(print_queue.get_dispatcher(), "submit", full)
        return await batch(client, [
            {"template_name": "kitchen.txt", "printer_code": "HOT_KITCHEN", "tickets": [kitchen_ticket("A")]},
        ])

    r = run_app(scenario)

    assert r.status_code == 503
    assert r.headers["retry-after"] == "1"
    assert r.json()["results"][0]["status"] == "not_printed"
    assert hot.connections == 0


def test_job_stuck_behind_a_slow_one_is_dropped_unprinted(make_printer, register, monkeypatch, send_timeline):
    from app.core.config import settings

    monkeypatch.setattr(settings, "print_wait_timeout_seconds", 0.3)
    monkeypatch.setattr(settings, "print_soft_retry_enabled", False)  # old contract: caller retries
    send_timeline.delay = 1.0
    slow = make_printer()
    register("HOT_KITCHEN", slow.port)
    first = [kitchen_ticket("FIRST")]
    second = [kitchen_ticket("SECOND")]

    async def scenario(client):
        job = lambda t: [{"template_name": "kitchen.txt", "printer_code": "HOT_KITCHEN", "tickets": t}]
        a = asyncio.ensure_future(batch(client, job(first)))
        await asyncio.sleep(0.1)  # let the first one start sending
        b = await batch(client, job(second))
        return await a, b

    ra, rb = run_app(scenario)

    assert ra.status_code == 200, "a job already on the wire waits for its real outcome"
    assert rb.status_code == 503
    assert rb.json()["results"][0]["status"] == "not_printed"
    assert slow.data == expected_frames("kitchen.txt", first), "the dropped job must never print"


def test_no_printer_returns_a_preview_and_sends_nothing(make_printer):
    r = run_app(lambda c: batch(c, [
        {"template_name": "kitchen.txt", "tickets": [kitchen_ticket("Soto"), kitchen_ticket("Rawon")]},
    ]))

    assert r.status_code == 200
    res = r.json()["results"][0]
    assert res["status"] == "preview"
    assert "SOTO" in res["html_preview"] and "RAWON" in res["html_preview"]


# --------------------------------------------------------------------------- #
# The single endpoint keeps its contract.
# --------------------------------------------------------------------------- #

def test_single_endpoint_contract_is_unchanged(make_printer, register):
    hot = make_printer()
    register("HOT_KITCHEN", hot.port)
    ticket = kitchen_ticket("Soto")

    ok = run_app(lambda c: c.post("/api/v1/initiate-print", json={
        "template_name": "kitchen.txt", "printer_code": "HOT_KITCHEN", "metadata": ticket}))
    bad = run_app(lambda c: c.post("/api/v1/initiate-print", json={
        "template_name": "kitchen.txt", "printer_code": "NO_SUCH", "metadata": ticket}))
    down_port = free_port()
    register("DEAD", down_port)
    down = run_app(lambda c: c.post("/api/v1/initiate-print", json={
        "template_name": "kitchen.txt", "printer_code": "DEAD", "metadata": ticket}))

    assert ok.status_code == 200 and ok.json()["success"] is True
    assert hot.data == expected_frames("kitchen.txt", [ticket])
    assert bad.status_code == 400
    assert down.status_code == 500
