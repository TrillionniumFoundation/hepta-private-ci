"""Single-threaded watchdog for POSIX pipes. No socket or shared memory."""
from contextlib import contextmanager
import os
from pathlib import Path
from select import select
from subprocess import PIPE, Popen
import sys
from time import monotonic
from types import SimpleNamespace

from ..runtime.worker import N, check


class TimedOut(TimeoutError):
    pass


class Clock:
    def arm(self, seconds):
        self.due = monotonic() + seconds

    def remaining(self):
        value = self.due - monotonic()
        if value <= 0:
            raise TimedOut("task deadline")
        return value


class Pipe:
    def __init__(self, file, clock):
        self.fd = file.fileno()
        self.clock = clock
        os.set_blocking(self.fd, False)

    def read(self, size):
        data = bytearray()
        while len(data) < size:
            ready, _, _ = select([self.fd], [], [], self.clock.remaining())
            if not ready:
                raise TimedOut("receipt deadline")
            try:
                chunk = os.read(self.fd, size - len(data))
            except BlockingIOError:
                continue
            if not chunk:
                break
            data.extend(chunk)
        return bytes(data)

    def write(self, data):
        view = memoryview(data)
        while view:
            _, ready, _ = select([], [self.fd], [], self.clock.remaining())
            if not ready:
                raise TimedOut("submission deadline")
            try:
                written = os.write(self.fd, view)
            except BlockingIOError:
                continue
            check(written > 0, "closed writer")
            view = view[written:]
        return len(data)

    def flush(self):
        pass  # writes use os.write directly


@contextmanager
def launch(length, run, mode, phase, audit, stall):
    script = Path(__file__).with_name("client.py").resolve()
    env = dict(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    clock = Clock()
    raw, pipes = [], []
    try:
        for i in range(N):
            command = [sys.executable, "-I", "-B", str(script), str(i), str(length),
                       run.hex(), mode, str(phase), "stall" if stall and i == N - 1 else "live"]
            p = Popen(command, stdin=PIPE, stdout=PIPE, env=env, close_fds=True, bufsize=0)
            raw.append(p)
            pipes.append(SimpleNamespace(stdin=Pipe(p.stdin, clock), stdout=Pipe(p.stdout, clock)))
        check(len({p.pid for p in raw}) == N, "distinct workers")
        yield pipes, clock
        for p in raw:
            check(p.wait(timeout=clock.remaining()) == 0 and not p.stdout.read(1), "worker exit")
        audit["complete"] = True
    finally:
        start = monotonic()
        audit["cleanup_start"] = start
        for p in raw:
            if p.poll() is None:
                p.kill()
        try:
            for p in raw:
                p.wait(timeout=max(0, start + 3 - monotonic()))
        finally:
            for p in raw:
                p.stdin.close()
                p.stdout.close()
            audit["reaped"] = sum(p.returncode is not None for p in raw)
            audit["cleanup_seconds"] = monotonic() - start
