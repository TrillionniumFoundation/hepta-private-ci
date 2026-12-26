"""Coordinator for global sums. Separate comparison processes run the former direct protocol."""
import json
import socket
import sys
from time import perf_counter_ns

import numpy as np

from ..hidden_clustering import coordinator as old, protocol as a
from ..hidden_federated import wire as w, server
from ..hidden_fit import projection as p
from . import local


def solve(pool, method, seed):
    if pool.size != 1:
        raise ValueError("aggregate endpoint count")
    packet, = pool.call(w.HELLO, local.START, seed, bytes([local.METHODS.index(method)]))
    n = a.U.unpack(packet)[0]
    if method == "linear":
        data, = pool.call(w.HELLO, local.LINEAR, seed, b"")
        values = np.frombuffer(data, w.F8)
        gram = server.unpack_upper(values[:server.TRI_X], w.D)
        rhs = values[server.TRI_X:].reshape(w.D, w.K)
        head = np.linalg.solve(gram+np.eye(w.D), rhs)
        return (head,), dict(n=n, objective=float((n-np.sum(rhs*head))/(2*n)))
    model, data = old.project(pool, seed, method, a.public_signs(seed), n)
    return model, dict(data, n=n)


def fit(method, seed, pairs):
    pool = w.Pool(len(pairs))
    pool.endpoints = [socket.socket(fileno=fd) for _, fd in pairs]
    for endpoint in pool.endpoints:
        endpoint.settimeout(120.)
    try:
        stream = sys.stdout.buffer
        stream.write(b"R")
        stream.flush()
        if sys.stdin.buffer.read(1) != b"G":
            raise PermissionError("no test signal")
        start = perf_counter_ns()
        if method in local.DIRECT:
            model, entry = old.train(pool, [j for j, _ in pairs], seed, method)
            info = dict(outer=entry["traffic"])
        else:
            model, entry = solve(pool, method, seed)
            info = dict(outer=pool.traffic, **entry)
        info["duration_ms"] = p.elapsed(start)
        payload = json.dumps(info, allow_nan=False).encode()
        stream.write(a.U.pack(len(payload))+payload+b"".join(w.binary(v) for v in model))
        stream.flush()
    finally:
        pool.close()


if __name__ == "__main__":
    fit(sys.argv[1], int(sys.argv[2]), [tuple(map(int, x.split(","))) for x in sys.argv[3:]])
