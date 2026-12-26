"""Trusted fixture scheduler. Only M packets travel from one worker to another."""
from contextlib import ExitStack
from pathlib import Path
from secrets import token_bytes
from subprocess import Popen, PIPE
import sys

import numpy as np

from .worker import END, F64, HEADER, HOST, K, N, PERIOD, check, read, send


def launches(length, run, stack):
    script = Path(__file__).with_name("worker.py").resolve()
    env = dict(OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1")
    procs = []
    for index in range(N):
        proc = stack.enter_context(Popen(
            [sys.executable, "-I", "-B", str(script), str(index), str(length), run.hex()],
            stdin=PIPE, stdout=PIPE, env=env, close_fds=True))
        stack.callback(proc.kill)
        procs.append(proc)
    check(len({p.pid for p in procs}) == N, "process identities")
    return procs


def traffic():
    return {op: dict(frames=0, payload=0, bytes=0) for op in "XPYSUMF"}


class Relay:
    def __init__(self, procs, run):
        self.procs, self.run = procs, run
        self.uploads, self.later = {}, []
        self.stats = traffic()
        self.faults = dict(omitted=0, delayed=0, expired=0, blackout=0)
        self.returned = set()

    def charge(self, op, body):
        counter = self.stats[op.decode()]
        counter["frames"] += 1
        counter["payload"] += len(body)
        counter["bytes"] += HEADER.size + len(body)

    def local(self, op, index, tick, body):
        check(op == b"X" or (op == b"Y" and len(self.returned) == N), "settlement barrier")
        send(self.procs[index].stdin, op, self.run, HOST, index, tick, body)
        self.charge(op, body)

    def receive(self, op, index, tick, size):
        kind, run, src, dst, stamp, body = read(self.procs[index].stdout)
        check((kind, run, src, dst, stamp, len(body)) ==
              (op, self.run, index, HOST, tick, size), "invalid response")
        self.charge(op, body)
        if op == b"P":
            check(index not in self.returned, "duplicate receipt")
            self.returned.add(index)
        return body

    def peer(self, tick, src, dst):
        # The only peer send path has no arbitrary payload argument.
        body = self.uploads[tick, src]
        check(src != dst and len(body) == 8 * K, "bad relay")
        send(self.procs[dst].stdin, b"M", self.run, src, dst, tick, body)
        self.charge(b"M", body)

    def boundary(self, tick, faults):
        b = tick // PERIOD
        for i in range(N):
            self.uploads[tick, i] = self.receive(b"U", i, tick, 8 * K)
        for dst in range(N):
            for src in range(N):
                if src == dst:
                    continue
                if faults and b in (5, 6):
                    self.faults["blackout"] += 1
                elif faults and src == (dst + 1) % N and dst == b % N:
                    self.faults["omitted"] += 1
                elif faults and src == (dst + 1) % N and dst == (b + 1) % N:
                    self.later.append((tick, src, dst))
                    self.faults["delayed"] += 1
                elif faults and b > 1 and src == (dst + 1) % N and dst == (b + 2) % N:
                    self.peer(tick - PERIOD, src, dst)
                    self.faults["expired"] += 1
                else:
                    self.peer(tick, src, dst)


def execute(tasks, faults=False):
    run = token_bytes(8)
    length = len(tasks)
    records = np.empty((length, N, 5, 2))
    decisions = []
    mask = np.zeros((length, N), dtype=bool)
    with ExitStack() as stack:
        procs = launches(length, run, stack)
        relay = Relay(procs, run)
        for t, batch in enumerate(tasks):
            check(len(batch) == N, "stream count")
            relay.returned.clear()
            if t and t % PERIOD == 0:
                relay.boundary(t, faults)
            else:
                for packet in relay.later:
                    relay.peer(*packet)
                relay.later.clear()
            # Index 0 only. The scheduler opens index 1 after every receipt.
            sizes = []
            for i in range(N):
                x = batch[i][0]
                check(x.shape == (len(x), K) and np.isin(x, [0, 0.5, 1]).all(), "input")
                sizes.append(len(x))
                relay.local(b"X", i, t, (2 * x).astype(np.uint8).tobytes())
            returned = []
            for i in range(N):
                body = relay.receive(b"P", i, t, 1 + 8 * sizes[i])
                check(body[0] in (0, 1), "invalid mode")
                mask[t, i] = body[0]
                returned.append(np.frombuffer(body[1:], dtype=F64))
            decisions.append(returned)
            check(len(relay.returned) == N, "global barrier")
            for i in range(N):
                y = batch[i][1]
                check(y.shape == (sizes[i],) and np.isin(y, [0, 1]).all(), "labels")
                relay.local(b"Y", i, t, y.astype(np.uint8).tobytes())
            for i in range(N):
                payload = relay.receive(b"S", i, t, 5 * 2 * 8)
                records[t, i] = np.frombuffer(payload, dtype=F64).reshape(5, 2)
        final = []
        discarded = 0
        for i, proc in enumerate(procs):
            body = relay.receive(b"F", i, length, END.size + 8 * N)
            discarded += END.unpack(body[:END.size])[0]
            final.append(np.frombuffer(body[END.size:], dtype=F64))
            check(proc.wait(timeout=15) == 0 and proc.stdout.read() == b"", "worker exit")
        check(not relay.later and discarded == relay.faults["delayed"] + relay.faults["expired"],
              "unexpected delivery count")
        info = dict(processes=N, barriers=length, header=HEADER.size, discarded=discarded,
                    operations=relay.stats, perturbations=relay.faults,
                    total_bytes=sum(v["bytes"] for v in relay.stats.values()))
        return info, records, decisions, mask, np.array(final), relay.uploads
