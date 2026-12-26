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
from neuro_joint.peers.gossip.transfer.directions.local import readout
from neuro_joint.peers.gossip.transfer.directions.reduce import LIVE, children as descendants, gather, own, root, route
from neuro_joint.peers.gossip.transfer.directions.wire import HEADER, decode, encode, parse


RECEIPT = Struct("<6I")


def serve(nonce, position, *specs):
    key, me = bytes.fromhex(nonce), int(position)
    clock = Clock()
    clock.arm(60)
    source = Pipe(sys.stdin.buffer, clock)
    original = narrow(local_decode(source.read(UPLOAD)))
    counts = np.frombuffer(source.read(D * 4), dtype='<u2').astype(np.int64).reshape(2, D)
    output = Pipe(sys.stdout.buffer, clock)
    with ExitStack() as files:
        ports = {}
        for entry in specs:
            other, r, w = map(int, entry.split(","))
            ports[other] = (Pipe(files.enter_context(os.fdopen(r, "rb", 0)), clock),
                            Pipe(files.enter_context(os.fdopen(w, "wb", 0)), clock))
        children = descendants(me)
        parent = (me-1)//2
        check(sorted(ports) == ([parent] if me else []) + children, "tree topology")
        for step, (rule, seed) in enumerate(LIVE):
            clock.arm(60)
            pooling = rule == "pool"
            stats = [0, 0, 0, 0, 0, 0]
            def send(peer, down, table):
                frame = encode(key, step, peer if down else me, down, table, pooling)
                stats[1] += ports[peer][1].write(frame)
                stats[2] += 1
                stats[3+int(down)] += int(table.wide)
            def receive(peer, down):
                edge = me if down else peer
                reader = ports[peer][0]
                head = reader.read(HEADER.size)
                count, _ = parse(key, step, edge, down, head, pooling)
                message = head + reader.read(count)
                stats[0] += len(message)
                return decode(key, step, edge, down, message, pooling)
            member = own(original[0], counts, rule)
            incoming = [receive(child, False) for child in children]
            local, mapping = gather(me, member, incoming, rule, seed)
            if me:
                send(parent, False, local)
                global_table = receive(parent, True)
            else:
                global_table = root(local)
            check(not local.wide or global_table.wide, "wrong fallback")
            assigned, outgoing = route(me, mapping, global_table)
            for child, packet in zip(children, outgoing, strict=True):
                send(child, True, packet)
            stats[5] = 255 if pooling else assigned
            prior = readout(original, counts, assigned, global_table)
            output.write(RECEIPT.pack(*stats) + prior.astype("<f8").tobytes())


def execute(packets, local_counts, expected, budgets, groups):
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
        for job, data, counts in zip(jobs, packets, local_counts, strict=True):
            check(len(data) == UPLOAD, "fixture width")
            fixture += Pipe(job.stdin, clock).write(data + counts.astype("<u2").tobytes())
            readers.append(Pipe(job.stdout, clock))
        error = total = frames = 0
        for i, (mode, _) in enumerate(LIVE):
            heads = 2 if mode == "pool" else 1
            clock.arm(60)
            counters, priors = [], []
            for reader in readers:
                length = RECEIPT.size + D * 8 * heads
                body = reader.read(length)
                check(len(body) == length, "audit size")
                fixture += len(body)
                counters.append(RECEIPT.unpack_from(body))
                priors.append(np.frombuffer(body, dtype="<f8", offset=RECEIPT.size).reshape(heads, D))
            budget = budgets[i]
            rx, tx, sent, wide_up, wide_down, _ = map(sum, zip(*counters, strict=True))
            assigned = [row[-1] for row in counters]
            check(np.array_equal(assigned, groups[i]), "wrong child ownership")
            check(rx == tx == budget["total"] and sent == budget["frames"], "payload disagreement")
            check((wide_up, wide_down) == (budget["wide_up"], budget["wide_down"]), "mode mismatch")
            error = max(error, float(np.abs(np.stack(priors) - expected[i]).max()))
            total += tx
            frames += sent
        for job in jobs:
            check(job.wait(timeout=clock.remaining()) == 0 and not job.stdout.read(1), "worker exit")
    check(error < 1e-12, "live predictions")
    return dict(processes=N, runs=len(LIVE), frames=frames, bytes=total,
                max_difference=error, fixture_bytes=fixture)


if __name__ == "__main__":
    serve(*sys.argv[1:])
