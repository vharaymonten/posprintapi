"""Soft retry: jobs dropped before reaching a printer are resent by the API."""
import asyncio
import json

from tests.conftest import free_port
from tests.test_batch_print import batch, expected_frames, kitchen_ticket, run_app

HOT = lambda tickets: [{"template_name": "kitchen.txt", "printer_code": "HOT_KITCHEN", "tickets": tickets}]


def failure_events():
    from app.core.config import settings

    path = settings.print_log_path
    if not path.exists():
        return []
    return [json.loads(line)["event"] for line in path.read_text().splitlines() if line.strip()]


def drop_first_submits(monkeypatch, count):
    """Make the dispatcher refuse the first *count* submits as if its backlog were full."""
    from app.core import print_queue
    from app.core.print_queue import QueueFullError

    dispatcher = print_queue.get_dispatcher()
    real = dispatcher.submit
    calls = {"n": 0}

    async def submit(job):
        calls["n"] += 1
        if calls["n"] <= count:
            raise QueueFullError("backlog full")
        return await real(job)

    monkeypatch.setattr(dispatcher, "submit", submit)
    return calls


def fast_retries(monkeypatch, delays="0.05,0.05,0.05"):
    from app.core.config import settings

    monkeypatch.setattr(settings, "print_soft_retry_delays", delays)


def wait_for(predicate, timeout=3.0):
    async def go():
        end = asyncio.get_event_loop().time() + timeout
        while asyncio.get_event_loop().time() < end:
            if predicate():
                return True
            await asyncio.sleep(0.02)
        return predicate()
    return go()


def test_dropped_job_answers_202_retrying_then_prints_exactly_once(make_printer, register, monkeypatch):
    fast_retries(monkeypatch)
    hot = make_printer()
    register("HOT_KITCHEN", hot.port)
    tickets = [kitchen_ticket("Nasi Goreng"), kitchen_ticket("Gado-gado")]

    async def scenario(client):
        drop_first_submits(monkeypatch, 1)
        r = await batch(client, HOT(tickets))
        printed_at_response = hot.connections
        await wait_for(lambda: hot.data)
        await asyncio.sleep(0.4)  # a duplicate, if any, would land here
        return r, printed_at_response

    r, printed_at_response = run_app(scenario)

    assert r.status_code == 202
    assert r.json()["success"] is True
    assert r.json()["results"][0]["status"] == "retrying"
    assert printed_at_response == 0, "the first attempt never reached the printer"
    assert hot.data == expected_frames("kitchen.txt", tickets)
    assert hot.connections == 1


def test_retries_back_off_and_give_up_without_printing(make_printer, register, monkeypatch):
    fast_retries(monkeypatch, "0.05,0.05")
    hot = make_printer()
    register("HOT_KITCHEN", hot.port)
    calls = {}

    async def scenario(client):
        calls["c"] = drop_first_submits(monkeypatch, 99)
        r = await batch(client, HOT([kitchen_ticket("A")]))
        await wait_for(lambda: "soft_retry_exhausted" in failure_events())
        return r

    r = run_app(scenario)

    assert r.status_code == 202
    assert calls["c"]["n"] == 1 + 2, "the original submit plus one per retry"
    assert hot.connections == 0
    assert "soft_retry_exhausted" in failure_events()


def test_job_that_started_sending_and_failed_is_never_retried(register, monkeypatch):
    fast_retries(monkeypatch)
    register("HOT_KITCHEN", free_port())  # switched off: the send itself fails
    calls = {}

    async def scenario(client):
        from app.core import print_queue

        dispatcher = print_queue.get_dispatcher()
        real = dispatcher.submit
        calls["n"] = 0

        async def counting(job):
            calls["n"] += 1
            return await real(job)

        monkeypatch.setattr(dispatcher, "submit", counting)
        r = await batch(client, HOT([kitchen_ticket("A")]))
        await asyncio.sleep(0.5)
        return r

    r = run_app(scenario)

    assert r.status_code == 500
    assert r.json()["results"][0]["status"] == "failed"
    assert calls["n"] == 1, "a failed send may be a partial slip, so it is not resent"


def test_job_waiting_too_long_behind_a_slow_one_is_retried_and_prints_after_it(
    make_printer, register, monkeypatch, send_timeline
):
    from app.core.config import settings

    monkeypatch.setattr(settings, "print_wait_timeout_seconds", 0.2)
    fast_retries(monkeypatch, "0.8")
    send_timeline.delay = 0.6
    slow = make_printer()
    register("HOT_KITCHEN", slow.port)
    first, second = [kitchen_ticket("FIRST")], [kitchen_ticket("SECOND")]

    async def scenario(client):
        a = asyncio.ensure_future(batch(client, HOT(first)))
        await asyncio.sleep(0.1)  # the first one is on the wire
        b = await batch(client, HOT(second))
        ra = await a
        await wait_for(lambda: len(slow.received) >= 2, timeout=4.0)
        await asyncio.sleep(0.3)
        return ra, b

    ra, rb = run_app(scenario)

    assert ra.status_code == 200
    assert rb.status_code == 202
    assert rb.json()["results"][0]["status"] == "retrying"
    assert slow.data == expected_frames("kitchen.txt", first) + expected_frames("kitchen.txt", second), \
        "each slip prints once, the retried one after the first"


def test_caller_is_told_not_printed_when_retry_is_off_or_full(make_printer, register, monkeypatch):
    from app.core.config import settings

    hot = make_printer()
    register("HOT_KITCHEN", hot.port)

    for name, value in (("print_soft_retry_max_pending", 0), ("print_soft_retry_delays", "")):
        monkeypatch.setattr(settings, name, value)

        async def scenario(client):
            drop_first_submits(monkeypatch, 99)
            return await batch(client, HOT([kitchen_ticket("A")]))

        r = run_app(scenario)
        assert r.status_code == 503, name
        assert r.headers["retry-after"] == "1"
        assert r.json()["results"][0]["status"] == "not_printed"
        monkeypatch.undo()
    assert hot.connections == 0


def test_pending_retries_are_capped(make_printer, register, monkeypatch):
    from app.core.config import settings

    fast_retries(monkeypatch, "5")
    monkeypatch.setattr(settings, "print_soft_retry_max_pending", 1)
    hot, bar = make_printer(), make_printer()
    register("HOT_KITCHEN", hot.port)
    register("BAR", bar.port)

    async def scenario(client):
        drop_first_submits(monkeypatch, 99)
        one = await batch(client, HOT([kitchen_ticket("A")]))
        two = await batch(client, [{"template_name": "bar.txt", "printer_code": "BAR", "tickets": [kitchen_ticket("B")]}])
        return one, two

    one, two = run_app(scenario)

    assert one.status_code == 202
    assert two.status_code == 503, "past the cap the caller keeps its own retry"
    assert two.json()["results"][0]["status"] == "not_printed"


def test_failure_outranks_retrying_in_the_http_status(make_printer, register, monkeypatch):
    fast_retries(monkeypatch, "5")
    bar = make_printer()
    register("BAR", bar.port)
    register("HOT_KITCHEN", free_port())  # dead: fails mid-send

    async def scenario(client):
        from app.core import print_queue
        from app.core.print_queue import QueueFullError

        dispatcher = print_queue.get_dispatcher()
        real = dispatcher.submit

        async def submit(job):
            if job.printer_key.endswith(f":{bar.port}"):
                raise QueueFullError("backlog full")  # BAR is saturated
            return await real(job)

        monkeypatch.setattr(dispatcher, "submit", submit)
        return await batch(client, [
            {"template_name": "bar.txt", "printer_code": "BAR", "tickets": [kitchen_ticket("A")], "ref": "bar"},
            {"template_name": "kitchen.txt", "printer_code": "HOT_KITCHEN", "tickets": [kitchen_ticket("B")], "ref": "hot"},
        ])

    r = run_app(scenario)

    assert r.status_code == 500
    by_ref = {x["ref"]: x["status"] for x in r.json()["results"]}
    assert by_ref == {"bar": "retrying", "hot": "failed"}


def test_pending_retries_are_logged_and_cancelled_on_shutdown(make_printer, register, monkeypatch):
    fast_retries(monkeypatch, "30")
    hot = make_printer()
    register("HOT_KITCHEN", hot.port)

    async def scenario(client):
        drop_first_submits(monkeypatch, 99)
        return await batch(client, HOT([kitchen_ticket("A")]))

    r = run_app(scenario)  # lifespan exit cancels the 30s wait

    assert r.status_code == 202
    assert "soft_retry_cancelled" in failure_events()
    assert hot.connections == 0


def test_a_retry_that_fails_mid_send_is_not_resent(register, monkeypatch):
    """Dropped once, then the printer turns out to be dead: the retry's own send
    fails, and that may be a partial slip, so no further retry is made."""
    fast_retries(monkeypatch, "0.05,0.05,0.05")
    register("HOT_KITCHEN", free_port())
    calls = {}

    async def scenario(client):
        calls["c"] = drop_first_submits(monkeypatch, 1)
        r = await batch(client, HOT([kitchen_ticket("A")]))
        await wait_for(lambda: "soft_retry_failed" in failure_events())
        await asyncio.sleep(0.4)  # more retries, if any, would be submitted here
        return r

    r = run_app(scenario)

    assert r.status_code == 202
    assert calls["c"]["n"] == 2, "the original submit plus exactly one retry"
    assert "soft_retry_failed" in failure_events()
