"""Trusted solver. Its only model payload is the selected pair of matrices."""
import json
import socket
import sys
from time import perf_counter_ns

from ..hidden_clustering import protocol as a, coordinator as solver
from ..hidden_federated import wire as w
from ..hidden_fit import projection as p
from . import ledger, owner


def solve(path, seed, stage, slots, pool):
    start = perf_counter_ns()
    data = pool.call(w.HELLO, owner.BEGIN, seed, bytes([stage]))
    if len(set(slots)) != len(slots) or any(len(packet) != 36 for packet in data):
        raise PermissionError("duplicate or malformed owner")
    stamps = {key: packet[4:] for key, packet in zip(slots, data, strict=True)}
    total = sum(a.U.unpack_from(packet)[0] for packet in data)
    ledger.allow(path, seed, stage, stamps)
    prepare = p.elapsed(start)
    model, info = solver.project(pool, seed, "exact", a.public_signs(seed), total)
    audit = dict(info, traffic=pool.traffic, rows=total, setup_ms=prepare, elapsed_ms=p.elapsed(start))
    return model, audit


def main(path, seed, stage, pairs):
    pool = w.Pool(len(pairs))
    pool.endpoints = [socket.socket(fileno=fd) for _, fd in pairs]
    for channel in pool.endpoints:
        channel.settimeout(120.)
    try:
        stream = sys.stdout.buffer
        stream.write(b"R")
        stream.flush()
        if sys.stdin.buffer.read(1) != b"G":
            raise PermissionError("missing start signal")
        model, info = solve(path, seed, stage, [j for j, _ in pairs], pool)
        # Separate local verification receipt on the harness channel. No moments or code vectors.
        sys.stderr.buffer.write(json.dumps(info, allow_nan=False).encode())
        stream.write(w.binary(model[0])+w.binary(model[1]))
    finally:
        pool.close()


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]),
         [tuple(map(int, value.split(","))) for value in sys.argv[4:]])
