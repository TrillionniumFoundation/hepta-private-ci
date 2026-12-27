"""Provision static descriptors, close parent copies, then handle only local panels."""
from contextlib import contextmanager, ExitStack
import os
from pathlib import Path
from secrets import token_bytes
from subprocess import PIPE, Popen
import sys

import numpy as np

from ..partial.deadlines import Clock, Pipe
from ..runtime.worker import F64, HEADER, HOST, K, N, check, read, send
from .peer import END, ports


@contextmanager
def clients(length, token, mode, cut):
    clock = Clock()
    procs, channels = [], []
    env = dict(OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1")
    script = str(Path(__file__).with_name("peer.py").resolve())
    with ExitStack() as children:
        with ExitStack() as held:
            endpoints = [[] for _ in range(N)]
            for i in range(N):
                for j in ports(mode, i):
                    if j > i:
                        incoming, send_i = os.pipe()
                        reverse, send_j = os.pipe()
                        for fd in (incoming, reverse, send_i, send_j):
                            held.callback(os.close, fd)
                        endpoints[i].append((j, reverse, send_i))
                        endpoints[j].append((i, incoming, send_j))
            for i in range(N):
                spec = [f"{j},{r},{w}" for j, r, w in endpoints[i]]
                fds = tuple(fd for _, r, w in endpoints[i] for fd in (r, w))
                child = children.enter_context(Popen(
                    [sys.executable, "-I", "-B", script, str(i), str(length), token.hex(), mode,
                     "cut" if cut else "normal", *spec], env=env, stdin=PIPE, stdout=PIPE,
                    close_fds=True, pass_fds=fds, bufsize=0))
                children.callback(child.kill)
                procs.append(child)
                channels.append((Pipe(child.stdin, clock), Pipe(child.stdout, clock)))
        # The parent has closed every copy of every peer descriptor.
        check(len({p.pid for p in procs}) == N, "worker identities")
        yield channels, clock
        for p in procs:
            check(p.wait(timeout=clock.remaining()) == 0 and not p.stdout.read(1), "worker exit")


def execute(tasks, mode, cut):
    length, run = len(tasks), token_bytes(8)
    predictions, fingerprints = [], []
    sent, received = np.zeros((2, N, N), dtype=int)
    local = 0
    with clients(length, run, mode, cut) as (pipes, clock):
        for t, batch in enumerate(tasks):
            clock.arm(30 if not t else 15)
            sizes = []
            check(len(batch) == N, "stream count")
            for i, (writer, _) in enumerate(pipes):
                x = batch[i][0]
                check(x.shape == (len(x), K) and np.isin(x, [0., .5, 1.]).all(), "panel")
                data = (2 * x).astype(np.uint8).tobytes()
                send(writer, b"X", run, HOST, i, t, data)
                sizes.append(len(x))
                local += HEADER.size + len(data)
            group = []
            for i, (_, reader) in enumerate(pipes):
                op, key, src, dst, tick, body = read(reader)
                check((op, key, src, dst, tick, len(body)) ==
                      (b"P", run, i, HOST, t, sizes[i] * 24), "receipt")
                group.append(np.frombuffer(body, dtype=F64).reshape(-1, 3))
                local += HEADER.size + len(body)
            check(len(group) == N, "incomplete forecasts")
            predictions.append(group)
            for i, (writer, _) in enumerate(pipes):
                y = batch[i][1]
                check(y.shape == (sizes[i],) and np.isin(y, [0, 1]).all(), "labels")
                data = y.astype(np.uint8).tobytes()
                send(writer, b"Y", run, HOST, i, t, data)
                local += HEADER.size + len(data)
        for i, (_, reader) in enumerate(pipes):
            op, key, src, dst, tick, body = read(reader)
            check((op, key, src, dst, tick, len(body)) ==
                  (b"F", run, i, HOST, length, END.size), "counter receipt")
            payload = END.unpack(body)
            sent[i], received[i] = payload[:N], payload[N:2 * N]
            fingerprints.append(payload[-1])
            local += HEADER.size + len(body)
    check(np.array_equal(sent, received.T), "unacknowledged messages")
    return predictions, fingerprints, sent, local
