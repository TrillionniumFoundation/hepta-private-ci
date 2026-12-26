"""Trusted coordinator. At most one selected hidden matrix is ever sent per release."""
from hashlib import sha256
import json
import socket
import sys
from time import perf_counter_ns

import numpy as np

from ..hidden_batch import ledger
from ..hidden_clustering import protocol as a
from ..hidden_federated import wire as w
from ..hidden_fit import projection as p
from ..hidden_two_pass import fit as two
from . import codec, local, solve


def merge(packets, d, fmt):
    values, bounds = zip(*(codec.decode_pair(msg, d, fmt) for msg in packets), strict=True)
    return sum(values), sum(bounds)


def run(pool, arm, seed, path):
    mode, btype, fmt = codec.route(arm)
    first = None
    records, params = [], []
    for stage in range(5):
        pool.reset()
        start = perf_counter_ns()
        packets = pool.call(w.HELLO, local.INIT+stage, seed, bytes([codec.ARMS.index(arm)]))
        counts = [a.U.unpack_from(msg)[0] for msg in packets]
        if (counts[0] == 0) != (stage == 4) or not all(counts[1:]):
            raise ValueError("bad membership")
        n = sum(counts)
        stamps = {idx: sha256(arm.encode()+body[4:36]).digest()
                  for idx, body in enumerate(packets) if counts[idx]}
        ledger.allow(path, seed, stage, stamps)
        traffic = pool.traffic.copy()
        setup_ms = p.elapsed(start)
        extra = {}
        if mode == "linear":
            if stage and any(packet[36:] for packet in packets[1:]):
                raise ValueError("unexpected owner delta")
            pieces = [body[36:] for body in (packets if not stage else packets[:1])]
            stats, bound = merge(pieces, w.D, fmt)
            first = stats if stage == 0 else first-stats
            radius = bound if stage == 0 else radius+bound
            head, diagnostics = solve.solve(first, w.D, radius, n, fmt != "f64")
            model = (head,)
        else:
            first = two.update(packets, two.first_width("normal"), stage, True, first)
            begin = perf_counter_ns()
            direction, selected = solve.select(first, seed, mode == "fixed")
            extra.update(selected=selected, selection_ms=p.elapsed(begin))
            packet = codec.encode(direction, btype)
            restored, _ = codec.decode(packet, btype, direction.shape)
            shift = solve.displacement(first, direction, restored)
            live = w.Pool(sum(count > 0 for count in counts))
            live.endpoints = [sock for sock, count in zip(pool.endpoints, counts, strict=True) if count]
            replies = live.call(w.HELLO, local.HEAD+stage, seed, packet)
            for k in traffic:
                traffic[k] += live.traffic[k]
            stats, bound = merge(replies, w.H+1, fmt)
            head, diagnostics = solve.solve(stats, w.H+1, bound, n, fmt != "f64", shift)
            model = (restored, head)
        records.append(dict(elapsed_ms=p.elapsed(start), setup_ms=setup_ms, n=n, traffic=traffic,
                            numeric=diagnostics, cache=first.nbytes+(16 if mode == "linear" else 0), **extra))
        params.append(model)
    return records, params


def main(arm, seed, path, fds):
    if len(fds) != 4 or len(set(fds)) != 4:
        raise ValueError("bad owner list")
    pool = w.Pool(4)
    pool.endpoints = [socket.socket(fileno=fd) for fd in fds]
    for handle in pool.endpoints:
        handle.settimeout(120.)
    try:
        out = sys.stdout.buffer
        out.write(b"R")
        out.flush()
        if sys.stdin.buffer.read(1) != b"G":
            raise PermissionError("missing start signal")
        records, params = run(pool, arm, seed, path)
        info = json.dumps(records, allow_nan=False).encode()
        out.write(a.U.pack(len(info))+info+b"".join(w.binary(v) for pair in params for v in pair))
    finally:
        pool.close()


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3], [int(x) for x in sys.argv[4:]])
