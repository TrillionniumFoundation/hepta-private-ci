"""Trusted staging process. No future rows are installed before their release barrier."""
import json
from pathlib import Path
import socket
import subprocess
import sys
from time import perf_counter_ns

import numpy as np
from sklearn.preprocessing import normalize

import hybrid as h
from .. import clinc as c
from ..hidden_clustering import run_workers as run
from ..hidden_federated import wire as w, study as history
from ..hidden_fit import projection
from ..hidden_transfer import corpus
from . import protocol as p

PACKAGE = "gradient_free.hidden_stream."


class Data:
    def __init__(self, repo):
        start = perf_counter_ns()
        identity = json.loads((history.HISTORY/"freeze.json").read_bytes())["identity"]
        raw = corpus.read(repo, "train")
        rows, _ = corpus.parse(raw)
        self.labels, self.held, split = corpus.partition(rows)
        if c.digest(raw) != identity["raw_sha256"] or split != identity["split"]:
            raise ValueError("training fixture drift")
        selected = corpus.select(rows, self.labels, self.held, False)
        self.text = [text for text, _ in selected]
        self.tasks = {}
        for sentence, task in selected:
            self.tasks.setdefault(task, []).append(sentence)
        first = [min((k for k in self.tasks if self.labels[k] == d),
                     key=lambda k: (-len(self.tasks[k]), k)) for d in range(10)]
        later = sorted(set(self.tasks)-set(first), key=c.key)
        self.order = first+later
        if len(self.order) != 27 or len(selected) != 6076:
            raise ValueError("wrong partition")
        self.domains = {i: self.labels[k] for i, k in enumerate(self.order)}
        texts = sum((self.tasks[k] for k in first), [])
        y = np.eye(10)[[d for d, k in enumerate(first) for _ in self.tasks[k]]]
        self.state, x = c.fit_features(texts, y)
        self.x0 = np.split(x, np.cumsum([len(self.tasks[key]) for key in first])[:-1])
        self.meta = dict(fit_rows=len(x), later_rows=len(selected)-len(x),
                         features=c.feature_digest(self.state), prepare_ms=projection.elapsed(start),
                         split=c.digest(c.canonical(self.order)))

    def activate(self, ids):
        table = {}
        vectorizer, _, svd, mu, sd = self.state
        for key in ids:
            if key < 10:
                table[key] = self.x0[key]
            else:
                texts = self.tasks[self.order[key]]
                vectors = normalize(vectorizer.transform(texts))
                table[key] = h.augment((svd.transform(vectors)-mu)/sd)
        return table


def launch(pool):
    for idx in range(4):
        left, right = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
        left.settimeout(180.)
        pool.endpoints.append(left)
        with right:
            fd = right.fileno()
            child = subprocess.Popen([sys.executable, "-B", "-m", PACKAGE+"local", str(fd), str(idx)],
                                     pass_fds=(fd,), env=run.environment(), stdin=subprocess.DEVNULL)
            pool.children.append(child)
    pool.call(w.HELLO, 0, 0, b"")


def unpack(data):
    count = p.U.unpack_from(data)[0]
    offset = 4+count
    meta = json.loads(data[4:offset])
    models = {}
    for arm in p.ARMS:
        width = 8*w.D*w.K if arm in ("linear", "fixed") else 8*w.WEIGHTS
        packet = data[offset:offset+width]
        models[arm] = ((np.frombuffer(packet, w.F8).reshape(w.D, w.K),)
                       if arm in ("linear", "fixed") else w.attributes(packet))
        offset += width
    if offset != len(data):
        raise ValueError("wrong harness receipt")
    return meta, models


def simulate(data, reverse, seed):
    pool = w.Pool(4)
    start = perf_counter_ns()
    try:
        launch(pool)
        owner_boot = projection.elapsed(start)
        fds = [sock.fileno() for sock in pool.endpoints]
        left, right = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
        left.settimeout(300.)
        with left, right, subprocess.Popen([sys.executable, "-B", "-m", PACKAGE+"trainer", str(seed),
                     str(int(reverse)), str(right.fileno()), *map(str, fds)], stdin=subprocess.DEVNULL,
                     env=run.environment(), pass_fds=(*fds, right.fileno())) as solver:
            right.close()
            if w.receive(left, 1) != (w.HELLO, 0, seed, b""):
                raise RuntimeError("trainer startup")
            setup = dict(owner_ms=owner_boot, launch_ms=projection.elapsed(start),
                         hello=pool.traffic.copy())
            models, stages, audit = [], [], {}
            for stage, (live, new, removed) in enumerate(p.stages(reverse)):
                mark = perf_counter_ns()
                admitted = data.activate(new)
                transform_ms = projection.elapsed(mark)
                audit.update(admitted)
                pool.reset()
                start_install = perf_counter_ns()
                messages = []
                for i in range(4):
                    if removed:
                        msg = bytes(t for t in removed if p.owner(t) == i)
                    else:
                        msg = b"".join(p.ITEM.pack(t, data.domains[t], len(a))+w.binary(a)
                                       for t, a in admitted.items() if p.owner(t) == i)
                    messages.append(msg)
                if any(pool.call(w.INSTALL, stage, seed, messages)):
                    raise RuntimeError("bad worker admission")
                install_ms = projection.elapsed(start_install)
                demand = b"".join(p.SIZE.pack(j, len(a)) for j, a in admitted.items())
                down = w.send(left, w.INSTALL, 0, stage, seed, demand)
                tag, index, key, payload = w.receive(left, 1)
                if (tag, index, key) != (w.INSTALL, stage, seed):
                    raise RuntimeError("invalid release")
                model_stats, collection = unpack(payload)
                model_stats.update(admitted=sum(map(len, admitted.values())),
                    removed=sum(len(audit[t]) for t in removed), transform_ms=transform_ms,
                    install_ms=install_ms, install=pool.traffic.copy(), audit_up=w.HEAD.size+len(payload),
                    sizes_down=down, wall_ms=projection.elapsed(mark))
                stages.append(model_stats)
                models.append(collection)
            if solver.wait(timeout=30):
                raise RuntimeError("solver failed")
    finally:
        if any(pool.close()):
            raise RuntimeError("unclean worker shutdown")
    setup["total_ms"] = projection.elapsed(start)
    return setup, stages, models, audit
