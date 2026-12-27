"""Controlled admission. Future text is projected only at its stage barrier."""
import json
import socket
import subprocess
import sys
from time import perf_counter_ns

import numpy as np

from ..hidden_clustering import run_workers as run
from ..hidden_federated import wire as w
from ..hidden_stream import protocol as p
from . import calibrate as cal, kernel as k

PACKAGE = "gradient_free.hidden_kernel."


def start_pool(pool, seed, reverse):
    for idx in range(4):
        left, right = socket.socketpair()
        left.settimeout(180.)
        pool.endpoints.append(left)
        with right:
            fd = right.fileno()
            cmd = [sys.executable, "-B", "-m", PACKAGE+"worker", str(fd), str(idx), str(seed), str(int(reverse))]
            pool.children.append(subprocess.Popen(cmd, stdin=subprocess.DEVNULL,
                                                 pass_fds=(fd,), env=run.environment()))
    if any(pool.call(w.HELLO, 0, seed, b"")):
        raise ValueError("invalid worker status")


def unpack(body):
    end = p.U.size+p.U.unpack_from(body)[0]
    metadata = json.loads(body[p.U.size:end])
    heads = {}
    for name in k.ARMS:
        count = (k.width(name)+1)*w.K
        heads[name] = np.frombuffer(body, dtype=w.F8, count=count, offset=end).reshape(-1, w.K)
        end += count*8
    if end != len(body):
        raise ValueError("trailing model data")
    return metadata, heads


def simulate(data, seed, reverse, config):
    pool = w.Pool(4)
    start = perf_counter_ns()
    try:
        start_pool(pool, seed, reverse)
        worker_ms = cal.duration(start)
        fds = [endpoint.fileno() for endpoint in pool.endpoints]
        left, right = socket.socketpair()
        left.settimeout(240.)
        args = [sys.executable, "-B", "-m", PACKAGE+"trainer", str(right.fileno()), str(seed),
                str(int(reverse)), *map(str, fds)]
        with left, right, subprocess.Popen(args, pass_fds=(*fds, right.fileno()),
                     env=run.environment(), stdin=subprocess.DEVNULL) as solver:
            right.close()
            initial_down = w.send(left, w.HELLO, 0, 0, seed, config)
            if w.receive(left, 1) != (w.HELLO, 0, seed, b""):
                raise ValueError("invalid solver status")
            setup = dict(owner_ms=worker_ms, bootstrap_ms=cal.duration(start),
                         hello=pool.traffic.copy(), config_bytes=initial_down+w.HEAD.size)
            audit, states, models = {}, [], []
            for phase, (_, new, gone) in enumerate(p.stages(reverse)):
                begin = perf_counter_ns()
                x = data.activate(new)
                transform_ms = cal.duration(begin)
                audit.update(x)
                install = perf_counter_ns()
                packets = []
                for idx in range(4):
                    if gone:
                        payload = bytes(t for t in gone if p.owner(t) == idx)
                    else:
                        payload = b"".join(p.ITEM.pack(t, data.domains[t], len(a))+w.binary(a)
                                           for t, a in x.items() if p.owner(t) == idx)
                    packets.append(payload)
                pool.reset()
                if any(pool.call(w.INSTALL, phase, seed, packets)):
                    raise ValueError("unexpected admission receipt")
                install_ms = cal.duration(install)
                request = b"".join(p.SIZE.pack(t, len(a)) for t, a in x.items())
                control = w.send(left, w.INSTALL, 0, phase, seed, request)
                tag, step, key, body = w.receive(left, 1)
                if (tag, step, key) != (w.INSTALL, phase, seed):
                    raise ValueError("invalid training receipt")
                stats, heads = unpack(body)
                states.append(dict(stats=stats, transform_ms=transform_ms, install_ms=install_ms,
                                   install=pool.traffic.copy(), sizes_down=control,
                                   audit_up=len(body)+w.HEAD.size, admitted=sum(map(len, x.values())),
                                   removed=sum(len(audit[t]) for t in gone), wall_ms=cal.duration(begin)))
                models.append(heads)
            if solver.wait(timeout=15):
                raise RuntimeError("solver failed")
    finally:
        if any(pool.close()):
            raise RuntimeError("worker failed")
    setup["total_ms"] = cal.duration(start)
    return dict(setup=setup, stages=states), models, audit
