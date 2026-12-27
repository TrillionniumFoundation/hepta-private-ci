"""Isolated local harness. One new coordinator and (when applicable) sum service per fit."""
from contextlib import ExitStack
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
from . import local, policy

PACKAGE = "gradient_free.hidden_aggregate."


def launch(pool):
    for _ in range(pool.size):
        left, right = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
        left.settimeout(120.)
        pool.endpoints.append(left)
        with right:
            fd = right.fileno()
            process = subprocess.Popen([sys.executable, "-B", "-m", PACKAGE+"local", str(fd)],
                                       env=run.environment(), pass_fds=(fd,), stdin=subprocess.DEVNULL)
            pool.children.append(process)
    pool.call(w.HELLO, 0, 0, b"")


def expected(method, m):
    if method in local.DIRECT:
        direct = run.budget(method, m, 0)
        return dict(outer={k: sum(v[k] for v in direct.values()) for k in pool_keys()})
    if method == "linear":
        one = dict(up=(server.TRI_X+w.D*w.K)*8+12, down=12, exchanges=1)
    else:
        one = server.budget("short" if method == "short" else "full", 0, 1)
    one["exchanges"] += 1
    one["up"] += 16
    one["down"] += 13
    inner = dict(exchanges=one["exchanges"], up=(one["up"]+32)*m, down=one["down"]*m)
    return dict(outer=one, inner=inner)


def pool_keys():
    return ("down", "up", "exchanges")


def fit(pool, active, method, seed, ledger):
    start = perf_counter_ns()
    fds = [pool.endpoints[j].fileno() for j in active]
    args = [f"{j},{fd}" for j, fd in zip(active, fds, strict=True)]
    base = [sys.executable, "-B", "-m"]
    with ExitStack() as stack:
        if method not in local.DIRECT:
            left, right = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
            stack.enter_context(left)
            stack.enter_context(right)
            service = stack.enter_context(subprocess.Popen(
                [*base, PACKAGE+"service", str(ledger), str(left.fileno()), method, str(seed), *args],
                env=run.environment(), pass_fds=(*fds, left.fileno()), stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE))
            left.close()
            fds, args = [right.fileno()], [f"0,{right.fileno()}"]
        runner = stack.enter_context(subprocess.Popen(
            [*base, PACKAGE+"coordinator", method, str(seed), *args], env=run.environment(), pass_fds=fds,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE))
        if method not in local.DIRECT:
            right.close()
            if service.stdout.read(1) != b"R":
                raise RuntimeError("service startup")
        if runner.stdout.read(1) != b"R":
            raise RuntimeError("coordinator startup")
        setup_ms = p.elapsed(start)
        raw, _ = runner.communicate(b"G", timeout=120)
        if runner.returncode != 0:
            raise RuntimeError("coordinator failed")
        length, = a.U.unpack_from(raw)
        info = json.loads(raw[a.U.size:a.U.size+length])
        body = raw[a.U.size+length:]
        if method not in local.DIRECT:
            transport, _ = service.communicate(timeout=120)
            if service.returncode:
                raise RuntimeError("sum failed")
            info.update(json.loads(transport))
        else:
            transport = b""
    info.update(start_ms=setup_ms, wall_ms=p.elapsed(start),
                audit_bytes=len(raw)+len(transport)+2+int(bool(transport)))
    for k, v in expected(method, len(active)).items():
        if v != info[k]:
            raise ArithmeticError("traffic mismatch")
    model = ((np.frombuffer(body, w.F8).reshape(w.D, w.K),) if method == "linear"
             else w.attributes(body))
    return model, info


def train(x, y, owners, root):
    pool = w.Pool(len(run.FOUR))
    try:
        start = perf_counter_ns()
        launch(pool)
        setup = dict(launch_ms=p.elapsed(start), hello=pool.traffic.copy())
        pool.reset()
        start = perf_counter_ns()
        pool.install(x, y, [np.flatnonzero(owners == j) for j in run.FOUR])
        setup.update(install_ms=p.elapsed(start), install=pool.traffic.copy())
        setup["rejections"] = policy.negatives(root/"reject.db")
        results = {}
        for phase, active in (("joined", run.FOUR), ("reduced", run.THREE)):
            if phase == "reduced":
                start = perf_counter_ns()
                pool.endpoints[0].close()
                if pool.children[0].wait(timeout=30) != 0:
                    raise RuntimeError("owner did not leave")
                setup["exit_ms"] = p.elapsed(start)
            models, records = {}, {}
            for seed in h.SEEDS:
                block, stats = {}, {}
                order = np.random.default_rng(18400+seed).permutation(local.METHODS).tolist()
                for method in order:
                    key = root/f"{seed}_{method}.db"
                    block[method], stats[method] = fit(pool, active, method, seed, key)
                models[seed], records[str(seed)] = block, dict(order=order, stats=stats)
            results[phase] = models, records
        return setup, results
    finally:
        if any(pool.close()):
            raise RuntimeError("bad worker exit")
