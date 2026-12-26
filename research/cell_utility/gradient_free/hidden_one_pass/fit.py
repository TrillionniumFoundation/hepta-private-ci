"""Trusted solver. Parameter-generating methods do not have access to row data."""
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
from ..hidden_two_pass import fit as two, moments
from . import hermite as e, local


class Subset(w.Pool):
    def __init__(self, pool, counts):
        super().__init__(sum(n > 0 for n in counts))
        self.total = sum(counts)
        self.endpoints = [sock for sock, n in zip(pool.endpoints, counts, strict=True) if n]

    def call(self, mode, step, seed, messages):
        if mode in (w.LOCAL, w.SYNC) and step == 0:
            messages = a.U.pack(self.total)+messages
        return super().call(mode, step, seed, messages)


def run(pool, arm, seed, path):
    method = arm.split("_")[0]
    delta = arm.endswith("_delta")
    cache = None
    records, params = [], []
    for stage in range(5):
        start = perf_counter_ns()
        pool.reset()
        packets = pool.call(w.HELLO, local.INIT+stage, seed, bytes([e.ARMS.index(arm)]))
        counts = [a.U.unpack_from(packet)[0] for packet in packets]
        if (counts[0] == 0) != (stage == 4) or not all(counts[1:]):
            raise ArithmeticError("wrong membership")
        stamps = {idx: sha256(arm.encode()+body[4:36]).digest()
                  for idx, body in enumerate(packets) if counts[idx]}
        ledger.allow(path, seed, stage, stamps)
        subset = Subset(pool, counts)
        total = sum(counts)
        setup_ms = p.elapsed(start)
        if arm in e.BP:
            if any(len(m) != 36 for m in packets):
                raise ArithmeticError("unexpected data")
            model, _ = server.gradients(subset, total, [n for n in counts if n], arm, seed)
            info = {}
        else:
            width = two.first_width("linear" if method == "linear" else "normal")
            values = two.update(packets, width, stage, delta, cache)
            if delta:
                cache = values
            if method in e.CONFIG:
                model, info = e.fit(values, seed, *e.CONFIG[method])
            elif method == "linear":
                model, info = moments.finish(method, seed, total, values)
            elif method == "normal":
                hidden = moments.hidden(values, method, seed)
                replies = subset.call(w.HELLO, local.HEAD+stage, seed, w.binary(hidden))
                stats = sum(np.frombuffer(msg, w.F8) for msg in replies)
                model, info = moments.finish(method, seed, total, stats, hidden)
            else:
                raise ValueError("bad algorithm")
        info.update(elapsed_ms=p.elapsed(start), setup_ms=setup_ms, n=total,
                    traffic={k: v+subset.traffic[k] for k, v in pool.traffic.items()},
                    cache=0 if cache is None else cache.nbytes)
        params.append(model)
        records.append(info)
    return records, params


def main(arm, seed, path, fds):
    if len(fds) != 4 or len(set(fds)) != 4:
        raise ValueError("incomplete session")
    pool = w.Pool(4)
    pool.endpoints = [socket.socket(fileno=fd) for fd in fds]
    for sock in pool.endpoints:
        sock.settimeout(120.)
    try:
        out = sys.stdout.buffer
        out.write(b"R")
        out.flush()
        if sys.stdin.buffer.read(1) != b"G":
            raise PermissionError("no start signal")
        records, params = run(pool, arm, seed, path)
        meta = json.dumps(records, allow_nan=False).encode()
        out.write(a.U.pack(len(meta))+meta+b"".join(w.binary(m) for pair in params for m in pair))
    finally:
        pool.close()


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3], [int(x) for x in sys.argv[4:]])
