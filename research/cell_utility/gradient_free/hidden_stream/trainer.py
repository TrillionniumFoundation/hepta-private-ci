"""Stateful training over task arrival metadata and worker channels. No test or feature rows."""
import copy
import json
import socket
import sys
from time import perf_counter_ns

import numpy as np

import hybrid as h
from .. import g1
from ..hidden_federated import wire as w, server
from ..hidden_fit import projection
from ..hidden_quantized import solve
from ..hidden_two_pass import moments
from . import protocol as p

LINEAR = server.TRI_X+w.D*w.K
WIDTH = {p.GRAM: LINEAR*8, p.FIXED: LINEAR*2+2,
         p.INPUT: 1+(server.TRI_X+3*w.D)*8, p.READ: server.PAIR*8}


def unpack(raw, mode):
    if len(raw) != WIDTH[mode]:
        raise ValueError("wrong task summary")
    if mode == p.FIXED:
        mid = 1+2*server.TRI_X
        return np.r_[p.decode(raw[:mid], server.TRI_X), p.decode(raw[mid:], w.D*w.K)]
    if mode == p.INPUT:
        label = raw[0]
        gram = np.frombuffer(raw, w.F8, count=server.TRI_X, offset=1)
        data = np.frombuffer(raw, w.F8, offset=1+8*server.TRI_X).reshape(w.D, 3)
        sums = np.zeros((w.D, 30))
        sums[:, 3*label:3*label+3] = data
        return np.r_[gram, sums.ravel()]
    return np.frombuffer(raw, w.F8)


class Adam:
    def __init__(self, seed):
        _, self.b, self.head = g1.init(np.empty((0, w.D)), np.empty((0, w.K)), seed)
        self.seed, self.step = seed, 0
        self.opt = [(np.zeros_like(v), np.zeros_like(v)) for v in (self.b, self.head)]

    def train(self, trainer, kind, live, new):
        target = live if kind in ("fresh_bp", "replay_bp") else new
        for _ in range(120 if kind == "fresh_bp" else 24):
            self.step += 1
            requests = p.choices(trainer.counts, (live, target), self.seed, self.step, kind == "mix_bp")
            body = w.binary(self.b)+w.binary(self.head)
            packets = [body+b"".join(p.SIZE.pack(t, n) for t, n in requests if p.owner(t) == i)
                       for i in range(4)]
            results = trainer.pool.call(w.SYNC, self.step, self.seed, packets)
            gradients = [w.attributes(r) for r in results]
            n = 0
            for t, count in requests:
                rows = count or trainer.counts[t]
                trainer.count(t, rows)
                n += rows
            grads = [(sum(g[j] for g in gradients)+v)/n for j, v in enumerate((self.b, self.head))]
            h.adam((self.b, self.head), grads, self.opt, self.step)


class Trainer:
    def __init__(self, pool, seed):
        self.pool, self.seed = pool, seed
        self.caches, self.totals, self.counts = {}, {}, {}
        self.online, self.origin, self.arrivals = {}, {}, []

    def count(self, task, amount=None):
        n = self.counts[task] if amount is None else amount
        if task in self.new:
            self.new_rows += n
        else:
            self.old_rows += n

    def collect(self, mode, tasks, direction=None):
        groups = [[t for t in tasks if p.owner(t) == i] for i in range(4)]
        prefix = b"" if direction is None else w.binary(direction)
        packets = [prefix+bytes(group) for group in groups]
        replies = self.pool.call(w.HELLO, mode, self.seed, packets)
        for t in tasks:
            self.count(t)
        if mode == p.HEAD:
            return sum(np.frombuffer(reply, w.F8) for reply in replies)
        width = WIDTH[mode]
        pieces = {}
        for group, reply in zip(groups, replies, strict=True):
            if len(reply) != len(group)*width:
                raise ValueError("wrong packet length")
            for j, task in enumerate(group):
                pieces[task] = reply[j*width:(j+1)*width]
        return pieces

    def additive(self, method, mode, direction=None):
        cache = self.caches.setdefault(method, {})
        incoming = self.collect(mode, self.new, direction) if self.new else {}
        for t in self.new:
            if t in cache:
                raise PermissionError("duplicate task")
            cache[t] = incoming[t]
            values = unpack(incoming[t], mode)
            if method not in self.totals:
                self.totals[method] = np.zeros_like(values)
            self.totals[method] += values
        for task in self.removed:
            self.totals[method] -= unpack(cache.pop(task), mode)
        if set(cache) != set(self.live):
            raise ValueError("cache membership")
        total = self.totals[method]
        if mode == p.FIXED:
            expected = sum(unpack(raw, mode) for raw in cache.values())
            self.integer_match = bool(np.array_equal(expected, total))
            if not self.integer_match:
                raise ArithmeticError("integer update mismatch")
            return np.ldexp(total.astype(float), -p.SHIFT)
        return total

    def solve(self, method):
        if method in ("linear", "fixed"):
            mode = p.GRAM if method == "linear" else p.FIXED
            stat = self.additive(method, mode)
            return (moments.readout(stat, w.D)[0],)
        if method == "refresh":
            stat = self.additive(method, p.INPUT)
            b, choice = solve.select(stat, self.seed, False)
            self.choice = choice
            pair = self.collect(p.HEAD, self.live, b)
            return b, moments.readout(pair, w.H+1)[0]
        if method == "frozen":
            if not hasattr(self, "base"):
                rows = self.collect(p.INPUT, self.new)
                stat = sum(unpack(rows[idx], p.INPUT) for idx in self.new)
                self.base, self.base_choice = solve.select(stat, self.seed, False)
            self.choice = self.base_choice
            pair = self.additive(method, p.READ, self.base)
            return self.base, moments.readout(pair, w.H+1)[0]
        if method == "fresh_bp":
            state = Adam(self.seed)
            state.train(self, method, self.live, self.new)
            return state.b, state.head
        if self.removed:
            state = copy.deepcopy(self.origin[method])
            prefix = list(p.INITIAL)
            for tasks in self.arrivals[2:]:
                prefix.extend(tasks)
                state.train(self, method, tuple(prefix), tasks)
            self.online[method] = state
        else:
            if method not in self.online:
                self.online[method] = Adam(self.seed)
            state = self.online[method]
            state.train(self, method, self.live, self.new)
            if len(self.arrivals) == 1:
                self.origin[method] = copy.deepcopy(state)
        return state.b, state.head

    def phase(self, stage, populations, assignment):
        self.live, self.new, self.removed = assignment
        if set(populations) != set(self.new):
            raise PermissionError("task admission mismatch")
        if self.new:
            self.arrivals.append(self.new)
        for idx in self.removed:
            del self.counts[idx]
        self.counts.update(populations)
        if set(self.counts) != set(self.live):
            raise PermissionError("invalid membership")
        models, result = {}, {}
        order = np.random.default_rng(19000+self.seed+1000*stage).permutation(p.ARMS).tolist()
        for method in order:
            self.integer_match, self.choice = None, None
            self.new_rows, self.old_rows = 0, 0
            self.pool.reset()
            start = perf_counter_ns()
            models[method] = self.solve(method)
            elapsed = projection.elapsed(start)
            cache = sum(len(v) for v in self.caches.get(method, {}).values())
            total = self.totals[method].nbytes if method in self.totals else 0
            result[method] = dict(ms=elapsed, traffic=self.pool.traffic.copy(), cache=cache,
                                  total=total, new_rows=self.new_rows, old_rows=self.old_rows,
                                  integer=self.integer_match, choice=self.choice)
        return dict(stats=result, order=order, active=sum(self.counts.values())), models


def main(seed, reverse, fd, nodes):
    pool = w.Pool(4)
    pool.endpoints = [socket.socket(fileno=j) for j in nodes]
    for item in pool.endpoints:
        item.settimeout(180.)
    trainer = Trainer(pool, seed)
    try:
        with socket.socket(fileno=fd) as signal:
            w.send(signal, w.HELLO, 1, 0, seed, b"")
            for stage, assignment in enumerate(p.stages(reverse)):
                op, idx, key, data = w.receive(signal, 0)
                if (op, idx, key) != (w.INSTALL, stage, seed):
                    raise PermissionError("bad control")
                result, models = trainer.phase(stage, dict(p.SIZE.iter_unpack(data)), assignment)
                meta = json.dumps(result, allow_nan=False).encode()
                output = b"".join(w.binary(v) for arm in p.ARMS for v in models[arm])
                w.send(signal, w.INSTALL, 1, stage, seed, p.U.pack(len(meta))+meta+output)
    finally:
        pool.close()


if __name__ == "__main__":
    main(int(sys.argv[1]), bool(int(sys.argv[2])), int(sys.argv[3]), [int(t) for t in sys.argv[4:]])
