"""Test harness: real app, real sockets, a fake printer.

Settings are read once at import, so the environment is pointed at a temp dir
*before* anything from ``app`` is imported.
"""
import os
import socket
import tempfile
import threading
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="printerapi-tests-"))
os.environ["PRINTER_SQLITE_DB_PATH"] = str(_TMP / "printers.sqlite3")
os.environ["PRINTER_PRINT_LOG_PATH"] = str(_TMP / "print_failures.log")
os.environ["PRINTER_ERROR_LOG_PATH"] = str(_TMP / "errors.log")
os.environ["PRINTER_PRINTERS_CONFIG_PATH"] = str(_TMP / "no-printers.yaml")  # absent: no seeding
os.environ["PRINTER_PRINT_WAIT_TIMEOUT_SECONDS"] = "3.0"
os.environ["PRINTER_PRINT_MAX_ATTEMPTS"] = "1"
os.environ["PRINTER_PRINT_CONNECT_TIMEOUT_SECONDS"] = "0.5"

import pytest  # noqa: E402


class FakePrinter:
    """A thermal printer on 127.0.0.1 that records what it is sent."""

    def __init__(self) -> None:
        self.received: list[bytes] = []
        self.connections = 0
        self._lock = threading.Lock()
        self._server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._server.bind(("127.0.0.1", 0))
        self._server.listen(32)
        self.port = self._server.getsockname()[1]
        self._stopped = False
        threading.Thread(target=self._accept_loop, daemon=True).start()

    def _accept_loop(self) -> None:
        while not self._stopped:
            try:
                conn, _ = self._server.accept()
            except OSError:
                return
            with self._lock:
                self.connections += 1
            threading.Thread(target=self._handle, args=(conn,), daemon=True).start()

    def _handle(self, conn: socket.socket) -> None:
        chunks = []
        try:
            while True:
                data = conn.recv(65536)
                if not data:
                    break
                chunks.append(data)
        finally:
            conn.close()
            with self._lock:
                self.received.append(b"".join(chunks))

    @property
    def data(self) -> bytes:
        return b"".join(self.received)

    def close(self) -> None:
        self._stopped = True
        self._server.close()


def free_port() -> int:
    """A port nothing listens on, for a printer that is switched off."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def make_printer():
    made: list[FakePrinter] = []

    def factory() -> FakePrinter:
        p = FakePrinter()
        made.append(p)
        return p

    yield factory
    for p in made:
        p.close()


@pytest.fixture
def register():
    """Register printer codes in the app's SQLite registry, replacing any old row."""
    from app.core.db import sqlite_conn
    from app.schemas.printer import PrinterCreate
    from app.services.printer_service import printer_service

    def do(code: str, port: int, host: str = "127.0.0.1"):
        with sqlite_conn() as conn:
            conn.execute("DELETE FROM printers WHERE printer_code = ?", (code,))
        return printer_service.register(
            PrinterCreate(name=code, printer_code=code, host=host, port=port)
        )

    return do


@pytest.fixture
def send_timeline(monkeypatch):
    """Record when each send to a device starts and ends.

    ``delay`` stretches every send so concurrent sends would visibly overlap.
    The dispatcher's promise is that sends to one physical device never do.
    """
    import time

    from app.services.print_service import print_service as ps

    real = ps.send_buffer
    spans: list[tuple[str, float, float]] = []

    class Timeline:
        delay = 0.0

        def overlaps(self, device: str | None = None) -> int:
            """Pairs of sends to the same device that ran at the same time."""
            count = 0
            rows = sorted((s for s in spans if device in (None, s[0])), key=lambda s: s[1])
            for i, (dev_a, _, end_a) in enumerate(rows):
                for dev_b, start_b, _ in rows[i + 1:]:
                    if dev_a == dev_b and start_b < end_a:
                        count += 1
            return count

        @property
        def sends(self) -> int:
            return len(spans)

    timeline = Timeline()

    def wrapped(printer, buffer, **kw):
        start = time.monotonic()
        time.sleep(timeline.delay)
        ok = real(printer, buffer, **kw)
        spans.append((ps.device_key(printer), start, time.monotonic()))
        return ok

    monkeypatch.setattr(ps, "send_buffer", wrapped)
    return timeline
