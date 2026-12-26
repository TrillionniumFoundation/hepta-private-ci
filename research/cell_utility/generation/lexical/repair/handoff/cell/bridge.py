"""A one-purpose, in-memory local owner. Only two simulated sources and one reader."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import struct
import subprocess
from threading import Event, Lock

from .....data import require
from ...context.explore import pack


class Host:
    def __init__(self, process):
        self.process = process
        self.lock = Lock()
        self.serving = Lock()
        self.revision = 0
        self.sent = self.received = 0

    def _write(self, data):
        n = self.process.stdin.write(data)
        self.process.stdin.flush()
        require(n == len(data), "complete request")
        self.sent += n

    def _read(self, size):
        value = self.process.stdout.read(size)
        require(len(value) == size, "complete response")
        self.received += size
        return value

    def _command(self, data):
        self._write(data)
        status = self._read(1)
        require(status in (b"\x01", b"\x00"), "reader status")
        return status == b"\x01"

    def allow_mock_mms(self, snapshots):
        with self.lock:
            require(self.revision == 0 and len(snapshots) == 3, "new study process")
            require(self._command(b"M"+b"".join(map(pack, snapshots))), "approved in-memory model")
            self.revision = 1

    def withdraw(self, scope):
        code = {"A": b"A", "B": b"B", "reader": b"X"}[scope]
        with self.lock:
            require(self.revision > 0, "enrolled")
            self.revision += 1
            require(self._command(code), "synchronous withdrawal receipt")

    def serve(self, answers, apply, pause=lambda _stage: None):
        """One outstanding batch at a time. A withdrawal can interleave before dispatch."""
        n = len(answers)
        require(1 <= n <= 256, "bounded simulation")
        with self.serving:
            with self.lock:
                rev = self.revision
                ready = self._command(b"P"+struct.pack("<H", n)+bytes(answers))
            if not ready:
                return "disabled", None
            pause("prepared")
            with self.lock:
                released = self._command(b"T")
                if not released:
                    require(rev != self.revision, "queued result revoked")
                    return "discarded_native", None
                values = struct.unpack("<"+"h"*n, self._read(2*n))
            pause("released")
            with self.lock:
                if rev != self.revision:
                    return "discarded_host", None
                return "committed", apply(values)


@contextmanager
def reader(binary, ledger):
    with subprocess.Popen([str(binary)], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
        host = Host(process)
        try:
            yield host
        finally:
            process.stdin.close()
            require(not process.stdout.read(1) and process.wait() == 0, "native shutdown")
            ledger.append((host.sent, host.received))


def revoke_during(host, answers, apply, when, source):
    """Force the ordering with a barrier, without sleeps or assumed process speed."""
    arrived, resume = Event(), Event()
    def gate(stage):
        if stage == when:
            arrived.set()
            require(resume.wait(30), "withdrawal acknowledged")
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(host.serve, answers, apply, gate)
        try:
            require(arrived.wait(30), "reader at requested barrier")
            host.withdraw(source)
        finally:
            resume.set()
        result = pending.result()
    expected = {"prepared": "discarded_native", "released": "discarded_host"}[when]
    require(result == (expected, None), "old result cannot dispatch")
    return result[0]


def bill(ledger):
    sent = sum(x for x, _ in ledger)
    received = sum(y for _, y in ledger)
    return dict(processes=len(ledger), sent=sent, received=received, total=sent+received)
