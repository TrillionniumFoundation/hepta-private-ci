"""Trusted sum process. Only the approved sequence and shape can pass this boundary."""
import json
import socket
import sys
from time import perf_counter_ns

import numpy as np

from ..hidden_clustering import protocol as a
from ..hidden_federated import wire as w, server
from ..hidden_fit import projection as p
from . import local, policy


def itinerary(method):
    if method == "linear":
        yield w.HELLO, local.LINEAR, 0, server.TRI_X+w.D*w.K
        return
    last = 8 if method == "short" else 48
    tag = w.SHORT if method == "short" else w.FULL
    yield tag, 0, 80, server.TRI_X+w.ROWS
    for step in range(last+1):
        n = 1+(w.ROWS if step < last else 0)
        if step in p.ROUNDS:
            n += len(p.SCALES)*server.PAIR
        yield w.PROJECT, step, w.ROWS*8, n


def request(sock, tag, number, seed, length):
    mode, step, key, data = w.receive(sock, 0)
    if (mode, step, key, len(data)) != (tag, number, seed, length):
        raise PermissionError("out-of-policy frame")
    if tag == w.PROJECT and not np.isfinite(np.frombuffer(data, w.F8)).all():
        raise PermissionError("bad coefficients")
    return data


def sum_vectors(packets, count):
    if any(len(body) != count*8 for body in packets):
        raise PermissionError("malformed owner")
    values = sum(np.frombuffer(item, w.F8) for item in packets)
    if not np.isfinite(values).all():
        raise PermissionError("bad numeric value")
    return w.binary(values)


def serve(path, pool, channels, link, method, seed):
    msg = request(link, w.HELLO, local.START, seed, 1)
    if msg != bytes([local.METHODS.index(method)]):
        raise PermissionError("unexpected training arm")
    packets = pool.call(w.HELLO, local.START, seed, msg)
    if any(len(packet) != 36 for packet in packets):
        raise PermissionError("invalid snapshot")
    receipts = {idx: pkt[4:] for idx, pkt in zip(channels, packets, strict=True)}
    total = sum(a.U.unpack_from(r)[0] for r in packets)
    start = perf_counter_ns()
    policy.allow(path, method, seed, receipts)
    ledger_ms = p.elapsed(start)
    w.send(link, w.HELLO, 1, local.START, seed, a.U.pack(total))
    for tag, num, length, count in itinerary(method):
        msg = request(link, tag, num, seed, length)
        if tag in (w.FULL, w.SHORT) and msg != a.public_signs(seed).tobytes():
            raise PermissionError("wrong codebook")
        summaries = pool.call(tag, num, seed, msg)
        w.send(link, tag, 1, num, seed, sum_vectors(summaries, count))
    return dict(inner=pool.traffic, ledger_ms=ledger_ms)


def main(path, fd, method, seed, pairs):
    channels = [idx for idx, _ in pairs]
    if len(set(channels)) != len(pairs):
        raise PermissionError("duplicate participant")
    pool = w.Pool(len(pairs))
    pool.endpoints = [socket.socket(fileno=descriptor) for _, descriptor in pairs]
    for sock in pool.endpoints:
        sock.settimeout(120.)
    try:
        with socket.socket(fileno=fd) as link:
            link.settimeout(120.)
            sys.stdout.buffer.write(b"R")
            sys.stdout.buffer.flush()
            info = serve(path, pool, channels, link, method, seed)
            sys.stdout.buffer.write(json.dumps(info, allow_nan=False).encode())
    finally:
        pool.close()


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3], int(sys.argv[4]),
         [tuple(map(int, v.split(","))) for v in sys.argv[5:]])
