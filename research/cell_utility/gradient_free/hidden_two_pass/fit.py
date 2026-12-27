"""Trusted solver with at most two exchanges. The correction cache lives only in this process."""
from hashlib import sha256
import json
import socket
import sys
from time import perf_counter_ns

import numpy as np

from ..hidden_batch import ledger
from ..hidden_clustering import protocol as a
from ..hidden_federated import wire as w, server
from ..hidden_fit import projection as p
from . import local, moments


def first_width(method):
    if method == "linear":
        return server.TRI_X+w.D*w.K
    if method == "random":
        return server.PAIR
    return server.TRI_X+30*w.D


def update(packets, width, stage, delta, cache):
    pieces = []
    for idx, packet in enumerate(packets):
        required = (idx == 0) if (stage and delta) else (stage != 4 or idx != 0)
        if len(packet) != 36+int(required)*width*8:
            raise ValueError("bad first-pass packet")
        if required:
            pieces.append(np.frombuffer(packet, w.F8, offset=36))
    if stage and delta:
        return cache-pieces[0]
    return sum(pieces)


def run(pool, arm, seed, path):
    method, delta = moments.unpack(arm)
    results, models = [], []
    cache = None
    for stage in range(5):
        start = perf_counter_ns()
        pool.reset()
        info = pool.call(w.HELLO, local.INIT+stage, seed, bytes([moments.ARMS.index(arm)]))
        counts = [a.U.unpack_from(packet)[0] for packet in info]
        if (counts[0] == 0) != (stage == 4) or not all(counts[1:]):
            raise ValueError("wrong active set")
        total = sum(counts)
        identity = {idx: sha256(arm.encode()+value[4:36]).digest()
                    for idx, value in enumerate(info) if counts[idx]}
        ledger.allow(path, seed, stage, identity)
        stat = update(info, first_width(method), stage, delta, cache)
        if delta:
            cache = stat
        first_ms, first = p.elapsed(start), pool.traffic.copy()
        pool.reset()
        directions = None
        build_ms = 0.
        second = pool.traffic.copy()
        if method in moments.BOTH:
            midpoint = perf_counter_ns()
            directions = moments.hidden(stat, method, seed)
            build_ms = p.elapsed(midpoint)
            target = w.Pool(sum(count > 0 for count in counts))
            target.endpoints = [sock for sock, count in zip(pool.endpoints, counts, strict=True) if count]
            replies = target.call(w.HELLO, local.HEAD+stage, seed, w.binary(directions))
            if any(len(message) != len(directions)*len(p.SCALES)*server.PAIR*8 for message in replies):
                raise ValueError("bad readout")
            stat = sum(np.frombuffer(message, w.F8) for message in replies)
            second = target.traffic
        model, record = moments.finish(method, seed, total, stat, directions)
        record.update(duration_ms=p.elapsed(start), first_ms=first_ms, build_ms=build_ms, rows=total,
                      first=first, second=second, cache_bytes=0 if not delta else cache.nbytes,
                      bytes=first["down"]+first["up"]+second["up"]+second["down"])
        results.append(record)
        models.append(model)
    return results, models


def main(arm, seed, path, fds):
    if len(fds) != 4 or len(set(fds)) != 4:
        raise ValueError("incomplete session")
    pool = w.Pool(4)
    pool.endpoints = [socket.socket(fileno=fd) for fd in fds]
    for endpoint in pool.endpoints:
        endpoint.settimeout(120.)
    try:
        out = sys.stdout.buffer
        out.write(b"R")
        out.flush()
        if sys.stdin.buffer.read(1) != b"G":
            raise RuntimeError("bad harness signal")
        records, models = run(pool, arm, seed, path)
        meta = json.dumps(records, allow_nan=False).encode()
        out.write(a.U.pack(len(meta))+meta+b"".join(w.binary(m) for pair in models for m in pair))
    finally:
        pool.close()


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3], [int(x) for x in sys.argv[4:]])
