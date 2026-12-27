"""Exercise four local worker processes and independently restarted trusted solver processes."""
import json
import socket
import subprocess
import sys
from time import perf_counter_ns

import numpy as np

import hybrid as h
from ..hidden_clustering import run_workers as run
from ..hidden_federated import wire as w, server
from ..hidden_fit import projection as p
from . import ledger


PACKAGE = "gradient_free.hidden_batch."


def start_workers(pool):
    for idx in range(pool.size):
        left, right = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
        left.settimeout(120.)
        pool.endpoints.append(left)
        with right:
            fd = right.fileno()
            child = subprocess.Popen([sys.executable, "-B", "-m", PACKAGE+"owner", str(fd), str(idx)],
                                     pass_fds=(fd,), stdin=subprocess.DEVNULL, env=run.environment())
            pool.children.append(child)
    pool.call(w.HELLO, 0, 0, b"")


def expected(active):
    cost = server.budget("full", 0, active)
    cost["down"] += 13*active
    cost["up"] += 48*active
    cost["exchanges"] += 1
    return cost


def train(pool, path, seed, stage):
    begin = perf_counter_ns()
    slots = run.FOUR if stage != 4 else run.THREE
    fds = [pool.endpoints[j].fileno() for j in slots]
    args = [f"{j},{fd}" for j, fd in zip(slots, fds, strict=True)]
    with subprocess.Popen([sys.executable, "-B", "-m", PACKAGE+"fit", str(path), str(seed), str(stage),
                           *args], pass_fds=fds, env=run.environment(), stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
        if child.stdout.read(1) != b"R":
            raise RuntimeError("startup failure")
        startup = p.elapsed(begin)
        payload, summary = child.communicate(b"G", timeout=120)
        if child.returncode:
            raise RuntimeError("solver failure: "+summary.decode()[-350:])
    elapsed = p.elapsed(begin)
    audit = json.loads(summary)
    if audit["traffic"] != expected(len(slots)):
        raise ValueError("byte drift")
    audit.update(start_ms=startup, wall_ms=elapsed, model_bytes=len(payload), receipt_bytes=len(summary))
    return w.attributes(payload), audit


def run_all(x, y, owner, root):
    pool = w.Pool(4)
    try:
        start = perf_counter_ns()
        start_workers(pool)
        setup = dict(start_ms=p.elapsed(start), handshake=pool.traffic.copy())
        pool.reset()
        start = perf_counter_ns()
        pool.install(x, y, [np.flatnonzero(owner == j) for j in run.FOUR])
        setup.update(install_ms=p.elapsed(start), install=pool.traffic.copy(), rejects=ledger.negatives(root))
        outputs = []
        for stage in range(5):
            if stage == 4:
                start = perf_counter_ns()
                pool.endpoints[0].close()
                if pool.children[0].wait(timeout=20):
                    raise RuntimeError("owner exit")
                setup["exit_ms"] = p.elapsed(start)
            models, receipts = {}, {}
            for seed in h.SEEDS:
                models[seed], receipts[str(seed)] = train(pool, root/f"{seed}.db", seed, stage)
            outputs.append((models, receipts))
        return setup, outputs
    finally:
        if any(pool.close()):
            raise RuntimeError("owner failure")
