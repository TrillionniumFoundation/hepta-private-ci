"""One isolated four-shard training session, from launch to clean exit."""
import socket
import subprocess
import sys
from time import perf_counter_ns

import numpy as np

from ..hidden_clustering import run_workers as run
from ..hidden_federated import wire as w
from ..hidden_stream import protocol as p
from . import codec as q

COMMAND = [sys.executable, "-B", "-m", "gradient_free.hidden_packed.process"]


def ms(start):
    return (perf_counter_ns()-start)/1e6


def spawn(mode, name, seed, reverse, args, fds):
    cmd = COMMAND+[mode, name, str(seed), str(int(reverse)), *map(str, args)]
    return subprocess.Popen(cmd, env=run.environment(), pass_fds=tuple(fds), stdin=subprocess.DEVNULL)


def decode(payload, cfg):
    elapsed, pack, up, down, calls, cache, total, old, new, digest = q.RECEIPT.unpack_from(payload)
    raw = payload[q.RECEIPT.size:]
    meta = dict(training_ms=elapsed, pack_ms=pack, up=up, down=down, exchanges=calls,
                cache=cache, total=total, old=old, new=new, model=len(raw))
    model = (w.attributes(raw) if cfg is None else
             (np.frombuffer(raw, dtype=w.F8).reshape(cfg.d, w.K),))
    if any(not np.isfinite(a).all() for a in model):
        raise ArithmeticError("invalid trained model")
    return meta, model, digest


def control(s, pool, name, seed, reverse, data, config, setup, begin):
    cfg = q.Config.read(config)[0] if config else None
    setup["control"] = w.send(s, w.HELLO, 0, 0, seed, config)+w.HEAD.size
    if w.receive(s, 1) != (w.HELLO, 0, seed, b""):
        raise ValueError("bad trainer")
    setup["launch_ms"] = ms(begin)
    steps, models, raw, digests = [], [], {}, []
    for stage, (_, new, gone) in enumerate(p.stages(reverse)):
        start = perf_counter_ns()
        batch = data.activate(new)
        transform_ms = ms(start)
        raw.update(batch)
        install = perf_counter_ns()
        messages = []
        for j in range(4):
            if gone:
                messages.append(bytes(t for t in gone if p.owner(t) == j))
            else:
                messages.append(b"".join(p.ITEM.pack(t, data.domains[t], len(x))+w.binary(x)
                                         for t, x in batch.items() if p.owner(t) == j))
        pool.reset()
        if any(pool.call(w.INSTALL, stage, seed, messages)):
            raise ValueError("bad acknowledgment")
        install_ms = ms(install)
        request = b"".join(p.SIZE.pack(t, len(x)) for t, x in batch.items())
        phase_control = w.send(s, w.INSTALL, 0, stage, seed, request)
        tag, number, actual, payload = w.receive(s, 1)
        if (tag, number, actual) != (w.INSTALL, stage, seed):
            raise ValueError("unexpected receipt")
        stats, model, digest = decode(payload, cfg)
        models.append(model)
        digests.append(digest)
        raw_bytes = sum(x.nbytes for x in batch.values())
        admission = pool.traffic["up"]+pool.traffic["down"]-raw_bytes
        control_bytes = phase_control+w.HEAD.size+len(payload)+admission
        stats.update(ms=ms(start), control=control_bytes, raw=raw_bytes,
                     bytes=control_bytes+stats["up"]+stats["down"],
                     transform_ms=transform_ms, install_ms=install_ms)
        steps.append(stats)
    return steps, models, raw, digests


def simulate(name, seed, reverse, data, config):
    start = perf_counter_ns()
    pool = w.Pool(4)
    try:
        for j in range(4):
            left, right = socket.socketpair()
            left.settimeout(240.)
            pool.endpoints.append(left)
            with right:
                fd = right.fileno()
                pool.children.append(spawn("owner", name, seed, reverse, [j, fd], [fd]))
        if any(pool.call(w.HELLO, 0, seed, b"")):
            raise ValueError("bad owners")
        setup = dict(hello=pool.traffic["down"]+pool.traffic["up"], workers_ms=ms(start))
        left, right = socket.socketpair()
        left.settimeout(240.)
        fds = [right.fileno()]+[s.fileno() for s in pool.endpoints]
        with left, right, spawn("trainer", name, seed, reverse, fds, fds) as solver:
            right.close()
            steps, models, raw, digests = control(left, pool, name, seed, reverse, data, config, setup, start)
            if solver.wait(timeout=30):
                raise RuntimeError("training error")
    finally:
        if any(pool.close()):
            raise RuntimeError("worker error")
    wall = ms(start)
    amount = setup["hello"]+setup["control"]+sum(s["bytes"] for s in steps)
    if config and q.Config.read(config)[0].budget(5 if reverse else 4) != amount:
        raise ArithmeticError("byte counter drift")
    log = dict(setup=setup, steps=steps, e2e_ms=wall, bytes=amount,
               extra_four_heads=sum(s["model"]+w.HEAD.size for s in steps)*4,
               with_upload=amount+sum(s["raw"] for s in steps))
    return log, models, raw, digests
