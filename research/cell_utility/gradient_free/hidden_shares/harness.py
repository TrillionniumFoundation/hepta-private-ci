"""Trusted fixture staging and independent byte accounting for the nine barriers."""
import socket
import subprocess
import sys
from time import perf_counter_ns

import numpy as np

from ..hidden_clustering import run_workers as run
from ..hidden_federated import wire as w
from ..hidden_packed.harness import ms
from ..hidden_stream import protocol as p
from . import shares as s


def spawn(mode, seed, reverse, fds, prefix=()):
    args = [seed, int(reverse), *prefix, *fds]
    return subprocess.Popen([sys.executable, "-B", "-m", "gradient_free.hidden_shares.process",
                             mode, *map(str, args)], pass_fds=fds, env=run.environment(),
                            stdin=subprocess.DEVNULL)


def inject(pool, seq, seed, data, x, indices):
    payload = []
    for i in range(4):
        parts = []
        for (t, m), ids in indices.items():
            if m % 4 == i:
                parts.append(p.ITEM.pack(t, data.domains[t], len(ids))+w.binary(x[t][ids]))
        payload.append(b"".join(parts))
    pool.reset()
    if any(pool.call(w.INSTALL, seq, seed, payload)):
        raise ValueError("bad admission")
    return pool.traffic["up"]+pool.traffic["down"]


def run_stages(channel, pool, seed, reverse, skew, data, cfg, config):
    x, all_indices = {}, {}
    steps, models, checks = [], [], []
    padded_extra = 0
    for seq, (_, new, gone) in enumerate(s.schedule(reverse)):
        start = perf_counter_ns()
        ids = dict.fromkeys(t for t, _ in new)
        batch = data.activate(ids)
        x.update(batch)
        transform_ms = ms(start)
        index = {(t, m): part for t, a in batch.items()
                 for m, part in s.assignment(seed, t, len(a), skew).items()}
        if tuple(index) != new:
            raise ValueError("incomplete split")
        all_indices.update(index)
        fixture = sum(v.nbytes for v in batch.values())
        install = inject(pool, seq, seed, data, x, index) if new else 0
        ctrl = install-fixture
        removed = sum(len(all_indices[key]) for key in gone)
        demand = b"".join(s.PART.pack(t, m, len(index[t, m]) if new else 0) for t, m in new or gone)
        ctrl += w.send(channel, w.INSTALL, 0, seq, seed, demand)
        tag, stage, key, message = w.receive(channel, 1)
        if (tag, stage, key) != (w.INSTALL, seq, seed):
            raise ValueError("wrong receipt")
        ctrl += len(message)+w.HEAD.size
        duration, up, down, calls, cache, tasks, total, reads, digest = s.RECEIPT.unpack_from(message)
        head = np.frombuffer(message, w.F8, offset=s.RECEIPT.size).reshape(cfg.d, w.K)
        if not np.isfinite(head).all() or reads != len(gone):
            raise ArithmeticError("invalid update")
        checks.append(digest)
        models.append(head)
        elapsed = ms(start)
        expected_up = 4*w.HEAD.size*bool(new)+sum(s.length(cfg, len(g)) for g in index.values())
        expected_down = 4*(w.HEAD.size*bool(new)+len(config)*(seq == 0))+len(index)
        if (up, down, calls) != (expected_up, expected_down, int(bool(new))):
            raise ArithmeticError("wrong byte count")
        padded_extra += sum(cfg.task_bytes-s.length(cfg, len(g)) for g in index.values())
        steps.append(dict(ms=elapsed, transform_ms=transform_ms, training_ms=duration,
                          up=up, down=down, control=ctrl, calls=calls, bytes=ctrl+up+down,
                          source_bytes=cache, task_sums=tasks, total=total,
                          deleted_rows=removed, packets_deleted=reads, raw=fixture))
    return steps, x, models, checks, padded_extra, all_indices


def simulate(seed, reverse, skew, data, cfg, config):
    pool = w.Pool(4)
    begin = perf_counter_ns()
    try:
        for idx in range(4):
            left, right = socket.socketpair()
            left.settimeout(240.)
            pool.endpoints.append(left)
            with right:
                pool.children.append(spawn("owner", seed, reverse, (right.fileno(),), (idx,)))
        if any(pool.call(w.HELLO, 0, seed, b"")):
            raise RuntimeError("bad owners")
        setup = pool.traffic["up"]+pool.traffic["down"]
        left, right = socket.socketpair()
        left.settimeout(240.)
        fds = (right.fileno(), *[value.fileno() for value in pool.endpoints])
        with left, right, spawn("solver", seed, reverse, fds) as solver:
            right.close()
            setup += w.send(left, w.HELLO, 0, 0, seed, config)+w.HEAD.size
            if w.receive(left, 1) != (w.HELLO, 0, seed, b""):
                raise RuntimeError("bad solver")
            launch_ms = ms(begin)
            stages, x, models, checks, extra, indices = run_stages(
                left, pool, seed, reverse, skew, data, cfg, config)
            if solver.wait(timeout=30):
                raise RuntimeError("solver error")
    finally:
        if any(pool.close()):
            raise RuntimeError("worker error")
    elapsed = ms(begin)
    amount = setup+sum(v["bytes"] for v in stages)
    # Separate calculation for the unshortened full triangular format.
    expected = (5*2*w.HEAD.size+5*len(config)+2*5*4*2*w.HEAD.size
                +78*(p.ITEM.size+1+cfg.task_bytes)+s.PART.size*(78+36)
                +9*(2*w.HEAD.size+s.RECEIPT.size+cfg.d*w.K*8))
    if amount+extra != expected:
        raise ArithmeticError("baseline traffic mismatch")
    return dict(launch_ms=launch_ms, e2e_ms=elapsed, setup=setup, steps=stages, bytes=amount,
                padded_bytes=expected, with_install=amount+sum(v["raw"] for v in stages),
                min_rows=min(map(len, indices.values()))), x, models, checks, indices
