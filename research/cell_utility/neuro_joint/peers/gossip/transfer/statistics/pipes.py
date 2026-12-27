"""Each isolated interpreter receives only its own fit prior and slot counts."""
from contextlib import ExitStack
import os
from pathlib import Path
from secrets import token_bytes
from struct import Struct
from subprocess import PIPE, Popen
import sys

import numpy as np

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[5]))
from neuro_joint.peers.partial.deadlines import Clock, Pipe
from neuro_joint.peers.gossip.transfer.statistics.wire import (
    D, N, HEADER, SIZES, RULES, children, check, decode, encode, merge, own, parse)


STAMP = Struct("<6I")
IN_BYTES = D * 6
OUT_BYTES = STAMP.size + 4 * D * 4


def serve(nonce, position, *args):
    token, me = bytes.fromhex(nonce), int(position)
    deadline = Clock()
    deadline.arm(90)
    data = Pipe(sys.stdin, deadline).read(IN_BYTES)
    check(len(data) == IN_BYTES, "short fixture")
    p, n, k = np.frombuffer(data, dtype="<u2").astype(np.int64).reshape(3, D)
    output = Pipe(sys.stdout, deadline)
    with ExitStack() as files:
        links = {}
        for entry in args:
            other, r, w = map(int, entry.split(","))
            links[other] = (Pipe(files.enter_context(os.fdopen(r, "rb", 0)), deadline),
                            Pipe(files.enter_context(os.fdopen(w, "wb", 0)), deadline))
        parent = (me - 1)//2
        check(sorted(links) == ([parent] if me else []) + children(me), "tree links")
        for step, rule in enumerate(RULES):
            stats = [0, 0, 0, 0, 0, 0]
            def transmit(peer, down, packet):
                msg = encode(token, step, rule, down, N if down else SIZES[me], packet)
                stats[1+int(down)] += links[peer][1].write(msg)
                stats[3] += 1
                stats[4] += int(packet.wide)

            def receive(peer, down):
                port = links[peer][0]
                head = port.read(HEADER.size)
                size, _ = parse(token, step, rule, down, head)
                body = head + port.read(size)
                stats[0] += len(body)
                return decode(token, step, rule, down, N if down else SIZES[peer], body)

            local = own(p / 65535, np.stack((n, k)), rule)
            parts = [local, *(receive(child, False) for child in children(me))]
            result = merge(parts, rule, SIZES[me])
            if me:
                transmit(parent, False, result)
                result = receive(parent, True)
            for child in children(me):
                transmit(child, True, result)
            stats[5] = result.mass
            output.write(STAMP.pack(*stats) + result.x.astype("<u4").tobytes())


def audit(p, counts, expected):
    command = [sys.executable, "-I", "-B", str(Path(__file__).resolve()), token_bytes(8).hex()]
    env = dict(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    clock = Clock()
    jobs = []
    with ExitStack() as processes:
        with ExitStack() as handles:
            links = [[] for _ in range(N)]
            for i in range(1, N):
                up, tx = os.pipe()
                down, reply = os.pipe()
                for fd in (up, tx, down, reply):
                    handles.callback(os.close, fd)
                parent = (i-1)//2
                links[parent].append((i, up, reply))
                links[i].append((parent, down, tx))
            for i, ports in enumerate(links):
                args = [f"{other},{r},{w}" for other, r, w in ports]
                fds = tuple(fd for _, r, w in ports for fd in (r, w))
                job = processes.enter_context(Popen(
                    [*command, str(i), *args], env=env, stdin=PIPE, stdout=PIPE,
                    pass_fds=fds, bufsize=0))
                processes.callback(job.kill)
                jobs.append(job)
        check(len({job.pid for job in jobs}) == N, "not distinct workers")
        clock.arm(90)
        fixture = 0
        incoming = []
        for i, job in enumerate(jobs):
            msg = np.vstack((np.rint(p[i]*65535), counts[i])).astype("<u2").tobytes()
            check(len(msg) == IN_BYTES, "fixture shape")
            fixture += Pipe(job.stdin, clock).write(msg)
            incoming.append(Pipe(job.stdout, clock))
        costs = {}
        for rule in RULES:
            counters = []
            result, budget = expected[rule]
            for reader in incoming:
                msg = reader.read(OUT_BYTES)
                check(len(msg) == OUT_BYTES, "audit read")
                fixture += len(msg)
                stamp = STAMP.unpack_from(msg)
                counters.append(stamp)
                rows = np.frombuffer(msg, dtype="<u4", offset=STAMP.size).reshape(4, D)
                check(np.array_equal(rows, result.x) and stamp[5] == result.mass, "audit sum")
            rx, up, down, frames, wide, _ = map(sum, zip(*counters, strict=True))
            bill = dict(up=up, down=down, total=up+down, frames=frames, wide=wide)
            check(bill == budget and rx == up+down, "audit bytes")
            costs[rule] = bill
        for job in jobs:
            check(job.wait(timeout=clock.remaining()) == 0 and not job.stdout.read(1), "worker exit")
        return dict(processes=N, tables_checked=N*len(RULES), costs=costs, fixture_bytes=fixture)


if __name__ == "__main__":
    serve(*sys.argv[1:])
