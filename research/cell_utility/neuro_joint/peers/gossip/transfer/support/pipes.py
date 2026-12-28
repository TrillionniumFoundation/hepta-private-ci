"""One live POSIX binary tree repeats each frozen independent trial from scratch."""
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
from neuro_joint.peers.gossip.transfer.selector import UPLOAD, check, decode as local_decode
from neuro_joint.peers.gossip.transfer.compact.fields import D, N, narrow
from neuro_joint.peers.gossip.transfer.support.protocol import (
    HEADER, R, SCHEDULE, assign, broadcast, contribution, decode, encode, merge, parse, synthetic,
    without_self)
from neuro_joint.peers.gossip.transfer.overlap.solve import basis, fit


RECEIPT = Struct("<5I")
WITNESS = Struct("<I")


def serve(nonce, position, *specs):
    key, me = bytes.fromhex(nonce), int(position)
    clock = Clock()
    clock.arm(60)
    source = Pipe(sys.stdin.buffer, clock)
    original = narrow(local_decode(source.read(UPLOAD)))
    witness, = WITNESS.unpack(source.read(WITNESS.size))
    output = Pipe(sys.stdout.buffer, clock)
    with ExitStack() as files:
        ports = {}
        for entry in specs:
            other, r, w = map(int, entry.split(","))
            ports[other] = (Pipe(files.enter_context(os.fdopen(r, "rb", 0)), clock),
                            Pipe(files.enter_context(os.fdopen(w, "wb", 0)), clock))
        children = [i for i in (2*me + 1, 2*me + 2) if i < N]
        parent = (me-1)//2
        check(sorted(ports) == ([parent] if me else []) + children, "tree topology")
        for step, (rule, seed, case) in enumerate(SCHEDULE):
            clock.arm(60)
            local, proof = (synthetic(me, case) if case else (original, witness))
            stats = [0, 0, 0, 0, 0]
            def send(peer, down, table):
                frame = encode(key, step, peer if down else me, down, table)
                stats[1] += ports[peer][1].write(frame)
                stats[2] += 1
                stats[3+int(down)] += int(table.wide)
            def receive(peer, down):
                edge = me if down else peer
                reader = ports[peer][0]
                head = reader.read(HEADER.size)
                count, _ = parse(key, step, edge, down, head)
                message = head + reader.read(count)
                stats[0] += len(message)
                return decode(key, step, edge, down, message)
            own = contribution(local[0], proof, assign(rule, R, seed, me, local[0]))
            value = own
            for child in children:
                value = merge(value, receive(child, False))
            if me:
                send(parent, False, value)
                global_means = receive(parent, True)
            else:
                global_means = broadcast(value)
            for child in children:
                send(child, True, global_means)
            hist, moments = without_self(own, global_means)
            prior = fit(local, basis(R, hist), moments)[0].prior
            output.write(RECEIPT.pack(*stats) + prior.astype("<f8").tobytes())


def execute(packets, witnesses, expected, budgets):
    args = [sys.executable, "-I", "-B", str(Path(__file__).resolve()), token_bytes(8).hex()]
    env = dict(OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1")
    jobs = []
    clock = Clock()
    with ExitStack() as children:
        with ExitStack() as held:
            ports = [[] for _ in range(N)]
            for i in range(1, N):
                up, tx = os.pipe()
                down, reply = os.pipe()
                for fd in (up, down, tx, reply):
                    held.callback(os.close, fd)
                parent = (i - 1) // 2
                ports[parent].append((i, up, reply))
                ports[i].append((parent, down, tx))
            for i, links in enumerate(ports):
                fds = tuple(fd for _, r, w in links for fd in (r, w))
                flags = [f"{other},{r},{w}" for other, r, w in links]
                job = children.enter_context(Popen(
                    [*args, str(i), *flags], env=env, stdin=PIPE, stdout=PIPE,
                    pass_fds=fds, bufsize=0))
                children.callback(job.kill)
                jobs.append(job)
        check(len({job.pid for job in jobs}) == N, "distinct workers")
        clock.arm(60)
        fixture = 0
        readers = []
        for job, data, mask in zip(jobs, packets, witnesses, strict=True):
            check(len(data) == UPLOAD, "fixture width")
            fixture += Pipe(job.stdin, clock).write(data + WITNESS.pack(mask))
            readers.append(Pipe(job.stdout, clock))
        error = total = frames = 0
        for i in range(len(SCHEDULE)):
            clock.arm(60)
            counters, priors = [], []
            for reader in readers:
                length = RECEIPT.size + D * 8
                body = reader.read(length)
                check(len(body) == length, "audit size")
                fixture += len(body)
                counters.append(RECEIPT.unpack_from(body))
                priors.append(np.frombuffer(body, dtype="<f8", offset=RECEIPT.size))
            budget = budgets[i]
            rx, tx, sent, wide_up, wide_down = map(sum, zip(*counters, strict=True))
            check(rx == tx == budget["total"] and sent == budget["frames"], "payload disagreement")
            check((wide_up, wide_down) == (budget["wide_up"], budget["wide_down"]), "mode mismatch")
            error = max(error, float(np.abs(np.stack(priors) - expected[i]).max()))
            total += tx
            frames += sent
        for job in jobs:
            check(job.wait(timeout=clock.remaining()) == 0 and not job.stdout.read(1), "worker exit")
    check(error < 1e-12, "live predictions")
    return dict(processes=N, runs=len(SCHEDULE), frames=frames, bytes=total,
                max_difference=error, fixture_bytes=fixture)


if __name__ == "__main__":
    serve(*sys.argv[1:])
