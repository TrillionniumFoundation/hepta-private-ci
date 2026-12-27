"""One client. No archive imports or peer roster of models."""
from hashlib import sha256
import os
from pathlib import Path
from struct import Struct
import sys

import numpy as np

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from neuro_joint.peers.partial.deadlines import Clock, Pipe
from neuro_joint.peers.runtime.worker import F64, HOST, K, N, check, floats, read, send, weights


MODES = ("self", "dense", "periodic", "ring", "random", "butterfly")
END = Struct("<16H32s")


def ports(mode, me):
    check(mode in MODES and 0 <= me < N, "mode")
    if mode == "self":
        return ()
    if mode == "ring":
        return ((me - 1) % N, (me + 1) % N)
    if mode == "butterfly":
        return tuple(me ^ h for h in (1, 2, 4))
    return tuple(i for i in range(N) if i != me)


def neighbors(mode, me, t, cut):
    if not t or mode == "self":
        return 0, ()
    possible = ports(mode, me)
    if mode != "dense":
        degree = {"periodic": 7, "ring": 2, "random": 1, "butterfly": 1}[mode]
        rounds = 98 // degree
        k = t * rounds // 112
        if t > 112 or k == (t - 1) * rounds // 112:
            return 0, ()
        if mode == "random":
            offset = int(np.random.default_rng(2412267 + k).integers(1, N))
            possible = (me ^ offset,)
        elif mode == "butterfly":
            possible = (possible[(k - 1) % 3],)
    active = tuple(sorted(i for i in possible if not (
        cut and 33 <= t <= 64 and i // 4 != me // 4)))
    return len(possible), active


def simplex(z):
    ranked = np.sort(z)[::-1]
    shifts = (np.cumsum(ranked) - 1.0) / np.arange(1, len(z) + 1)
    index = np.flatnonzero(ranked > shifts)[-1]
    return np.maximum(z - shifts[index], 0.0)


class Learner:
    def __init__(self, me, run, mode, cut, endpoints):
        self.me, self.run, self.mode, self.cut = me, run, mode, cut
        check(set(endpoints) == set(ports(mode, me)), "peer descriptors")
        self.endpoints = endpoints
        self.sent, self.got = [0] * N, [0] * N
        self.local, self.trust = np.zeros(K), np.zeros(2)
        self.tracker = self.prior = weights(self.local)
        self.audit = sha256()
        self.t, self.pending = 0, None

    def exchange(self, current):
        delta = current - self.prior
        outgoing = self.tracker + delta
        self.prior = current
        degree, active = neighbors(self.mode, self.me, self.t, self.cut)
        if self.mode == "self":
            return current
        # Each direction has its own pipe. One small frame fits before reads.
        for i in active:
            send(self.endpoints[i][1], b"G", self.run, self.me, i, self.t, floats(outgoing))
            self.sent[i] += 1
        total = (degree + 1 - len(active)) * outgoing
        for i in active:
            code, key, src, dst, t, body = read(self.endpoints[i][0])
            check((code, key, src, dst, t, len(body)) ==
                  (b"G", self.run, i, self.me, self.t, K * 8), "misdirected state")
            z = np.frombuffer(body, dtype=F64)
            check(np.isfinite(z).all() and abs(z.sum() - 1) < 1e-10, "invalid state")
            self.got[i] += 1
            total += z
        return total / (degree + 1)

    def predict(self, raw):
        check(self.pending is None and len(raw) % K == 0, "prediction order")
        x = np.frombuffer(raw, dtype=np.uint8).reshape(-1, K) / 2.0
        check((x <= 1).all(), "ternary panel")
        current = weights(self.local)
        self.tracker = self.exchange(current)
        self.audit.update(floats(self.tracker))
        pooled = current if self.mode == "self" else simplex(self.tracker)
        votes = np.column_stack((x @ current, x @ pooled))
        mix = votes @ weights(self.trust)
        self.pending = x, votes
        return floats(np.column_stack((votes, mix)))

    def settle(self, raw):
        check(self.pending is not None, "settlement before forecast")
        x, votes = self.pending
        y = np.frombuffer(raw, dtype=np.uint8)
        check(len(y) == len(x) and (y <= 1).all(), "binary feedback")
        if len(x):
            self.local += ((x - y[:, None])**2).mean(axis=0)
            self.trust += ((votes - y[:, None])**2).mean(axis=0)
        self.pending = None
        self.t += 1


def serve(index, length, key, mode, partition, *spec):
    me, length, run = int(index), int(length), bytes.fromhex(key)
    clock = Clock()
    endpoints = {}
    opened = []
    for entry in spec:
        peer, r, w = map(int, entry.split(","))
        incoming, outgoing = os.fdopen(r, "rb", 0), os.fdopen(w, "wb", 0)
        opened.extend((incoming, outgoing))
        endpoints[peer] = Pipe(incoming, clock), Pipe(outgoing, clock)
    learner = Learner(me, run, mode, partition == "cut", endpoints)
    inbound, outbound = Pipe(sys.stdin.buffer, clock), Pipe(sys.stdout.buffer, clock)
    for t in range(length):
        clock.arm(30)
        header = (run, HOST, me, t)
        code, token, src, dst, tick, payload = read(inbound)
        check((code, token, src, dst, tick) == (b"X", *header), "input order")
        send(outbound, b"P", run, me, HOST, t, learner.predict(payload))
        code, token, src, dst, tick, payload = read(inbound)
        check((code, token, src, dst, tick) == (b"Y", *header), "settlement order")
        learner.settle(payload)
    final = END.pack(*learner.sent, *learner.got, learner.audit.digest())
    send(outbound, b"F", run, me, HOST, length, final)
    for channel in opened:
        channel.close()


if __name__ == "__main__":
    serve(*sys.argv[1:])
