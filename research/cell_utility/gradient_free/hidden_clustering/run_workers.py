"""Trusted harness. Install shards once, exclude one owner, then start a fresh coordinator."""
import json
import os
import socket
import subprocess
import sys
from time import perf_counter_ns

import numpy as np

import hybrid as h
from ..hidden_federated import wire as w, server
from ..hidden_fit import projection as p
from . import protocol as a

FOUR = (0, 1, 2, 3)
THREE = (1, 2, 3)
PACKAGE = "gradient_free.hidden_clustering."


def partition(y):
    owners = np.empty(len(y), np.uint8)
    labels = y.argmax(axis=1)
    for d in range(a.K):
        ids = np.flatnonzero(labels == d)
        edges = [(len(ids)*v)//100 for v in (70, 90, 98)]
        for j, rows in enumerate(np.split(ids, edges)):
            owners[rows] = (d+j) % 4
    return owners


def budget(method, m, rounds):
    """Derive bytes independently of the transport counters."""
    exact = method == "exact"
    init = dict(exchanges=2, down=(24+1+4)*m, up=(24+4+40*exact)*m)
    up = down = exchanges = 0
    if exact:
        # Three rank requests, two local score queries, three raw rows per domain.
        exchanges += 5
        down += (3*40+3*10*96*8)*m
        up += 3*10*96*8+2*10*(8+4)*m
    if method not in a.BP:
        # Eight Lloyd updates at most, then a final assignment receipt.
        exchanges += rounds+1
        down += rounds*(30*96*8+10*exact)*m
        up += (rounds*(30*(96*8+4)+10*exact)+32)*m
    clustering = dict(exchanges=exchanges, up=up+12*m*exchanges, down=down+12*m*exchanges)
    key = "full" if method in a.RULES else method
    # Labels used to require one byte per row. Local assignments now require zero.
    model = server.budget(key, 0, m)
    return dict(bootstrap=init, cluster=clustering, model=model)


def environment():
    env = os.environ.copy()
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS"):
        env[key] = "1"
    return env


def launch(pool):
    for _ in range(pool.size):
        left, right = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
        left.settimeout(120.)
        pool.endpoints.append(left)
        with right:
            fd = right.fileno()
            child = subprocess.Popen([sys.executable, "-B", "-m", PACKAGE+"owner", str(fd)],
                                     env=environment(), stdin=subprocess.DEVNULL, pass_fds=(fd,))
            pool.children.append(child)
    pool.call(w.HELLO, 0, 0, b"")


def decode(data, active):
    stats, models, offset = {}, {}, 0
    for seed in h.SEEDS:
        models[seed], stats[str(seed)] = {}, {}
        order = np.random.default_rng(17200+seed).permutation(a.METHODS).tolist()
        for method in order:
            length = a.U.unpack_from(data, offset)[0]
            offset += a.U.size
            summary = json.loads(data[offset:offset+length])
            offset += length
            rounds = summary.get("centroids", {}).get("rounds", 0)
            for phase, expected in budget(method, len(active), rounds).items():
                if summary[phase] != expected:
                    raise ArithmeticError(f"{method} {phase} byte mismatch")
            stats[str(seed)][method] = summary
            models[seed][method] = w.attributes(data[offset:offset+w.WEIGHTS*8])
            offset += w.WEIGHTS*8
    if offset != len(data):
        raise ValueError("unexpected trainer output")
    return models, stats


def coordinate(pool, active):
    start = perf_counter_ns()
    fds = [pool.endpoints[j].fileno() for j in active]
    args = [f"{i},{fd}" for i, fd in zip(active, fds, strict=True)]
    with subprocess.Popen([sys.executable, "-B", "-m", PACKAGE+"coordinator", *args],
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, env=environment(),
                          pass_fds=fds) as process:
        if process.stdout.read(1) != b"R":
            raise RuntimeError("coordinator startup failed")
        boot_ms = p.elapsed(start)
        try:
            data, _ = process.communicate(timeout=480)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            raise
        if process.returncode:
            raise RuntimeError("training failed")
    return (*decode(data, active), dict(start_ms=boot_ms, phase_ms=p.elapsed(start),
                                       offline_audit_bytes=1+len(data)))


def train_all(x, y, owners):
    pool = w.Pool(len(FOUR))
    try:
        start = perf_counter_ns()
        launch(pool)
        setup = dict(launch_ms=p.elapsed(start), hello=pool.traffic.copy())
        pool.reset()
        start = perf_counter_ns()
        shards = [np.flatnonzero(owners == j) for j in FOUR]
        pool.install(x, y, shards)
        setup.update(install_ms=p.elapsed(start), install=pool.traffic.copy(),
                     counts=list(map(len, shards)))
        first = coordinate(pool, FOUR)
        start = perf_counter_ns()
        pool.endpoints[0].close()
        if pool.children[0].wait(timeout=20):
            raise RuntimeError("withdrawal failure")
        setup["withdraw_ms"] = p.elapsed(start)
        second = coordinate(pool, THREE)
        return setup, first, second
    finally:
        if any(pool.close()):
            raise RuntimeError("unclean shutdown")
