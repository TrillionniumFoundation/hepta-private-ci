"""Trusted additive solver. The only training inputs are aggregate statistics."""
import json
import socket
import sys
from time import perf_counter_ns

import numpy as np

import hybrid as h
from ..hidden_federated import wire as w
from ..hidden_stream import protocol as p
from . import kernel as k, protocol as q


def collect(pool, stage, seed, name, prefix, tasks):
    if not tasks:
        return {}
    parts = [bytes(i for i in tasks if p.owner(i) == j) for j in range(4)]
    queries = [(prefix if stage == 0 else b"")+part for part in parts]
    replies = pool.call(w.PROJECT, k.ARMS.index(name), seed, queries)
    length = q.numbers(name)*8
    out = {}
    for ids, body in zip(parts, replies, strict=True):
        if len(body) != length*len(ids):
            raise ValueError("bad response length")
        for j, idx in enumerate(ids):
            out[idx] = body[j*length:(j+1)*length]
    return out


def execute(control, pool, seed, reverse):
    mode, stage, received, data = w.receive(control, 0)
    if (mode, stage, received) != (w.HELLO, 0, seed):
        raise ValueError("wrong session")
    settings = q.decode(data)
    states = {a: q.Running(a, ridge, rule) for a, (ridge, rule, _) in settings.items()}
    del data
    w.send(control, w.HELLO, 1, 0, seed, b"")
    for stage, (live, tasks, gone) in enumerate(p.stages(reverse)):
        tag, number, actual, body = w.receive(control, 0)
        counts = dict(p.SIZE.iter_unpack(body))
        if ((tag, number, actual) != (w.INSTALL, stage, seed) or tuple(counts) != tasks
                or len(body) != len(tasks)*p.SIZE.size or any(n < 8 for n in counts.values())):
            raise ValueError("invalid phase")
        stats, heads = {}, {}
        shift = (h.SEEDS.index(seed)+stage) % len(k.ARMS)
        for name in k.ARMS[shift:]+k.ARMS[:shift]:
            state = states[name]
            pool.reset()
            start = perf_counter_ns()
            updates = collect(pool, stage, seed, name, settings[name][-1], tasks)
            received = perf_counter_ns()
            state.update(counts, updates, gone)
            del updates
            updated = perf_counter_ns()
            heads[name] = state.solve()
            stop = perf_counter_ns()
            if (not np.isfinite(heads[name]).all() or set(state.cache) != set(live)
                    or pool.traffic != q.expected(name, stage, len(tasks))):
                raise ArithmeticError("inconsistent solver state")
            stats[name] = dict(ms=(stop-start)/1e6, collect_ms=(received-start)/1e6,
                               solve_ms=(stop-updated)/1e6, traffic=pool.traffic.copy(),
                               cache=sum(a.nbytes for a in state.cache.values()),
                               total=state.total.nbytes, head=heads[name].nbytes)
        metadata = json.dumps(stats, allow_nan=False, separators=(",", ":")).encode()
        result = p.U.pack(len(metadata))+metadata+b"".join(w.binary(heads[name]) for name in k.ARMS)
        w.send(control, tag, 1, stage, seed, result)


def main(fd, seed, reverse, *fds):
    if seed not in h.SEEDS or len(fds) != 4:
        raise ValueError("wrong process setup")
    pool = w.Pool(4)
    try:
        pool.endpoints = [socket.socket(fileno=value) for value in fds]
        for s in pool.endpoints:
            s.settimeout(180.)
        with socket.socket(fileno=fd) as control:
            execute(control, pool, seed, bool(reverse))
    finally:
        pool.close()


if __name__ == "__main__":
    main(*map(int, sys.argv[1:]))
