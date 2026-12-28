"""Measure cold launches, per-stage traffic, and complete five-state trajectories."""
import json
import socket
import subprocess
import sys
from time import perf_counter_ns

import numpy as np

import hybrid as h
from ..hidden_clustering import protocol as a, run_workers as run
from ..hidden_federated import wire as w, server
from ..hidden_fit import projection as p
from . import codec


PACKAGE = "gradient_free.hidden_quantized."


def budget(arm, stage):
    method, btype, fmt = codec.route(arm)
    live = 4 if stage < 4 else 3
    contributors = 1 if stage else 4
    setup = dict(up=4*48, down=4*13, exchanges=1)
    if method == "linear":
        setup["up"] += contributors*(codec.size(server.TRI_X, fmt)+codec.size(w.D*w.K, fmt))
    else:
        setup["exchanges"] += 1
        setup["up"] += contributors*(server.TRI_X+30*w.D)*8
        setup["up"] += live*(12+codec.size(server.TRI_Z, fmt)+codec.size((w.H+1)*w.K, fmt))
        setup["down"] += live*(12+codec.size(w.ROWS, btype, w.H))
    return setup


def launch(pool):
    for idx in range(4):
        left, right = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
        left.settimeout(120.)
        pool.endpoints.append(left)
        with right:
            fd = right.fileno()
            proc = subprocess.Popen([sys.executable, "-B", "-m", PACKAGE+"local", str(fd), str(idx)],
                                    pass_fds=(fd,), env=run.environment(), stdin=subprocess.DEVNULL)
            pool.children.append(proc)
    pool.call(w.HELLO, 0, 0, b"")


def train(pool, seed, arm, path):
    start = perf_counter_ns()
    fds = [sock.fileno() for sock in pool.endpoints]
    with subprocess.Popen([sys.executable, "-B", "-m", PACKAGE+"fit", arm, str(seed), str(path),
                           *map(str, fds)], pass_fds=fds, env=run.environment(), stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as proc:
        if proc.stdout.read(1) != b"R":
            raise RuntimeError("solver startup")
        init = p.elapsed(start)
        data, _ = proc.communicate(b"G", timeout=120)
        if proc.returncode:
            raise RuntimeError("fit failed")
    wall = p.elapsed(start)
    length, = a.U.unpack_from(data)
    offset = a.U.size+length
    records = json.loads(data[a.U.size:offset])
    linear = arm.startswith("linear_")
    width = w.D*w.K*8 if linear else w.WEIGHTS*8
    models = []
    for stage, entry in enumerate(records):
        if budget(arm, stage) != entry["traffic"]:
            raise ArithmeticError("packet accounting")
        body = data[offset:offset+width]
        if linear:
            model = (np.frombuffer(body, w.F8).reshape(w.D, w.K),)
        else:
            model = w.attributes(body)
        models.append(model)
        offset += width
    if len(models) != 5 or offset != len(data):
        raise ArithmeticError("parameter length")
    return models, dict(start_ms=init, wall_ms=wall, payload=5*width, receipts=length+a.U.size,
                        stages=records)


def all_arms(x, y, owner, root):
    pool = w.Pool(4)
    try:
        start = perf_counter_ns()
        launch(pool)
        setup = dict(launch_ms=p.elapsed(start), hello=pool.traffic.copy())
        pool.reset()
        start = perf_counter_ns()
        pool.install(x, y, [np.flatnonzero(owner == i) for i in range(4)])
        setup.update(install_ms=p.elapsed(start), install=pool.traffic.copy())
        models, records = {}, {}
        for seed in h.SEEDS:
            order = np.random.default_rng(18900+seed).permutation(codec.ARMS).tolist()
            fits, stats = {}, {}
            for arm in order:
                fits[arm], stats[arm] = train(pool, seed, arm, root/f"{seed}_{arm}.db")
            models[seed], records[str(seed)] = fits, dict(order=order, stats=stats)
        return setup, models, records
    finally:
        if any(pool.close()):
            raise RuntimeError("worker termination")
