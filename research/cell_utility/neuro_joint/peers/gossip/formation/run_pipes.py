"""Dedicated client links and one additional isolated selection process."""
from contextlib import contextmanager, ExitStack
import os
from pathlib import Path
from secrets import token_bytes
from subprocess import DEVNULL, PIPE, Popen
import sys

import numpy as np

from .choose import SERVICE, STOP
from .endpoint import receive
from ..peer import END
from ...partial.deadlines import Clock, Pipe
from ...runtime.worker import F64, HEADER, HOST, K, N, check, send


@contextmanager
def clients(key, mode):
    clock = Clock()
    script = str(Path(__file__).with_name("endpoint.py").resolve())
    env = dict(OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1")
    procs, channels = [], []
    with ExitStack() as children:
        with ExitStack() as held:
            slots = [*range(N)] + ([SERVICE] if mode == "learned" else [])
            spec = {i: [] for i in slots}
            if mode != "self":
                for i in range(N):
                    for j in slots:
                        if i >= j:
                            continue
                        ri, wj = os.pipe()
                        rj, wi = os.pipe()
                        for fd in (ri, wj, rj, wi):
                            held.callback(os.close, fd)
                        spec[i].append((j, ri, wi))
                        spec[j].append((i, rj, wj))
            for i in slots:
                args = [f"{j},{r},{w}" for j, r, w in spec[i]]
                fds = tuple(fd for _, r, w in spec[i] for fd in (r, w))
                stdio = DEVNULL if i == SERVICE else PIPE
                proc = children.enter_context(Popen(
                    [sys.executable, "-I", "-B", script, str(i), key.hex(), mode, *args],
                    stdin=stdio, stdout=stdio, close_fds=True, pass_fds=fds, env=env, bufsize=0))
                children.callback(proc.kill)
                procs.append(proc)
                if i != SERVICE:
                    channels.append((Pipe(proc.stdin, clock), Pipe(proc.stdout, clock)))
        check(len({proc.pid for proc in procs}) == len(slots), "process count")
        yield channels, clock
        for p in procs:
            check(p.wait(timeout=clock.remaining()) == 0, "exit")
            check(p.stdout is None or p.stdout.read() == b"", "surplus output")


def execute(tasks, mode):
    check(len(tasks) == STOP and mode in ("learned", "original", "self", "periodic"), "panel")
    key = token_bytes(8)
    result, fingerprints = [], []
    receivers, senders = np.zeros((2, N, N), dtype=int)
    total = 0
    with clients(key, mode) as (pipes, clock):
        for t, batch in enumerate(tasks):
            clock.arm(30)
            sizes = []
            check(len(batch) == N, "slot count")
            for i, (to, _) in enumerate(pipes):
                x = batch[i][0]
                check(x.shape == (len(x), K) and np.isin(x, [0., .5, 1.]).all(), "input")
                raw = (2 * x).astype(np.uint8).tobytes()
                send(to, b"X", key, HOST, i, t, raw)
                sizes.append(len(x))
                total += HEADER.size + len(raw)
            group = []
            for i, (_, source) in enumerate(pipes):
                body = receive(source, b"P", key, i, HOST, t)
                check(len(body) == 24 * sizes[i], "forecast shape")
                group.append(np.frombuffer(body, dtype=F64).reshape(-1, 3))
                total += HEADER.size + len(body)
            check(len(group) == N, "prediction barrier")
            result.append(group)
            for i, (to, _) in enumerate(pipes):
                y = batch[i][1]
                check(y.shape == (sizes[i],) and np.isin(y, [0, 1]).all(), "labels")
                send(to, b"Y", key, HOST, i, t, y.astype(np.uint8).tobytes())
                total += HEADER.size + len(y)
        for i, (_, source) in enumerate(pipes):
            body = receive(source, b"F", key, i, HOST, STOP)
            fields = END.unpack(body)
            senders[i], receivers[i] = fields[:N], fields[N:2 * N]
            fingerprints.append(fields[-1])
            total += HEADER.size + len(body)
    check(np.array_equal(senders, receivers.T), "peer transmission")
    return result, senders, fingerprints, total
