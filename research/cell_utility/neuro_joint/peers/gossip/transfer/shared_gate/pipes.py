"""Live local test of both passes. Fold fitting stays with the trusted fixture."""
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
from neuro_joint.peers.gossip.transfer.shared_gate.wire import (
    N, D, GROUPS, BINS, HEADER, check, children, own, gather, root, route,
    centroid_header, centroid_decode, centroid_encode, gate_header, gate_decode,
    gate_encode, coefficients, validate)


STAMP = Struct("<6I")
CENTROID_BYTES = 1 + GROUPS + GROUPS*D


def serve(token, position, *ports):
    key, me = bytes.fromhex(token), int(position)
    clock = Clock()
    clock.arm(90)
    source, output = Pipe(sys.stdin, clock), Pipe(sys.stdout, clock)
    packet = source.read(6*D)
    check(len(packet) == 6*D, "local packet")
    p, n, k = np.frombuffer(packet, dtype="<u2").astype(np.int64).reshape(3, D)
    with ExitStack() as streams:
        links = {}
        for spec in ports:
            other, r, w = map(int, spec.split(","))
            links[other] = (Pipe(streams.enter_context(os.fdopen(r, "rb", 0)), clock),
                            Pipe(streams.enter_context(os.fdopen(w, "wb", 0)), clock))
        parent = (me-1)//2
        check(sorted(links) == ([parent] if me else [])+children(me), "tree")
        stats = [0]*6

        def send(peer, down, phase, item):
            encode = centroid_encode if phase == 1 else gate_encode
            raw = encode(key, phase, peer if down else me, down, item)
            stats[2*(phase-1)+int(down)] += links[peer][1].write(raw)
            stats[4] += 1

        def receive(peer, down, phase):
            edge = me if down else peer
            port = links[peer][0]
            head = port.read(HEADER.size)
            if phase == 1:
                size, _ = centroid_header(key, phase, edge, down, head)
            else:
                size = gate_header(key, phase, down, head)
            msg = head + port.read(size)
            stats[5] += len(msg)
            decode = centroid_decode if phase == 1 else gate_decode
            return decode(key, phase, edge, down, msg)

        data = own(p/65535., np.stack((n,k)), "ward")
        subtotal, mapping = gather(me, data, [receive(c, False, 1) for c in children(me)], "ward", 0)
        if me:
            send(parent, False, 1, subtotal)
            table = receive(parent, True, 1)
        else:
            table = root(subtotal)
        assigned, outbound = route(me, mapping, table)
        for child, item in zip(children(me), outbound, strict=True):
            send(child, True, 1, item)
        output.write(bytes([assigned])+table.counts.astype("u1").tobytes()+table.values.astype("u1").tobytes())
        raw = source.read(4*BINS)
        check(len(raw) == 4*BINS, "gate input")
        terms = np.frombuffer(raw, dtype="<i2").astype(np.int64).reshape(2,BINS)
        validate(terms, 1)
        for c in children(me):
            terms += receive(c, False, 2)
        if me:
            send(parent, False, 2, terms)
            result = receive(parent, True, 2)
        else:
            result = coefficients(terms)
        for child in children(me):
            send(child, True, 2, result)
        output.write(STAMP.pack(*stats)+result.astype("u1").tobytes())


def audit(p, counts, table, labels, rows, weights, bill1, bill2):
    cmd = [sys.executable, "-B", "-I", str(Path(__file__).resolve()), token_bytes(8).hex()]
    env = dict(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    jobs = []
    clock = Clock()
    with ExitStack() as processes:
        with ExitStack() as handles:
            links = [[] for _ in range(N)]
            for i in range(1, N):
                up, write = os.pipe()
                down, reply = os.pipe()
                for fd in (up, write, down, reply):
                    handles.callback(os.close, fd)
                parent = (i-1)//2
                links[parent].append((i, up, reply))
                links[i].append((parent, down, write))
            for i, ports in enumerate(links):
                fds = tuple(fd for _,r,w in ports for fd in (r,w))
                flags = [f"{other},{r},{w}" for other,r,w in ports]
                job = processes.enter_context(Popen([*cmd, str(i), *flags], env=env,
                                                    pass_fds=fds, stdin=PIPE, stdout=PIPE,
                                                    bufsize=0))
                processes.callback(job.kill)
                jobs.append(job)
        check(len({job.pid for job in jobs}) == N, "distinct workers")
        clock.arm(90)
        fixture = 0
        sources = [Pipe(job.stdout, clock) for job in jobs]
        sinks = [Pipe(job.stdin, clock) for job in jobs]
        for i, port in enumerate(sinks):
            data = np.vstack((np.rint(p[i]*65535), counts[i])).astype("<u2").tobytes()
            fixture += port.write(data)
        for i, port in enumerate(sources):
            msg = port.read(CENTROID_BYTES)
            check(len(msg) == CENTROID_BYTES and msg[0] == labels[i], "wrong assignment")
            mass = np.frombuffer(msg[1:GROUPS+1], dtype="u1")
            x = np.frombuffer(msg[GROUPS+1:], dtype="u1").reshape(GROUPS,D)
            check(np.array_equal(mass, table.counts) and np.array_equal(x, table.values), "wrong table")
            fixture += len(msg)
        # Do not release second-pass input until every first-pass table matches.
        for i, port in enumerate(sinks):
            fixture += port.write(rows[i].astype("<i2").tobytes())
        stats = []
        for port in sources:
            msg = port.read(STAMP.size+BINS)
            check(len(msg) == STAMP.size+BINS and
                  np.array_equal(np.frombuffer(msg[STAMP.size:], dtype="u1"), weights), "gate weights")
            fixture += len(msg)
            stats.append(STAMP.unpack_from(msg))
        u1, d1, u2, d2, frames, received = map(sum, zip(*stats, strict=True))
        check((u1, d1, u2, d2) == (bill1["up"], bill1["down"], bill2["up"], bill2["down"])
              and received == u1+d1+u2+d2 and frames == bill1["frames"]+bill2["frames"], "bill")
        for job in jobs:
            check(job.wait(timeout=clock.remaining()) == 0 and not job.stdout.read(1), "worker exit")
        return dict(processes=N, frames=frames, bytes=received, fixture_bytes=fixture,
                    checked_tables=N, checked_weight_vectors=N)


if __name__ == "__main__":
    serve(*sys.argv[1:])
