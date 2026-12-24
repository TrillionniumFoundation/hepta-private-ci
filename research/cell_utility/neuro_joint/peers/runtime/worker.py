"""Standalone worker. Intentionally no project imports or path to the fixture."""
from struct import Struct
import sys

import numpy as np


N, K, PERIOD = 8, 12, 8
HOST = N
HEADER = Struct("<2sc8sBBHI")
END = Struct("<I")
LIMIT = 1024 * K
F64 = "<f8"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def send(pipe, op, run, src, dst, tick, body):
    check(len(body) <= LIMIT and len(run) == 8 and len(op) == 1, "frame length")
    data = HEADER.pack(b"P1", op, run, src, dst, tick, len(body)) + body
    check(pipe.write(data) == len(data), "short write")
    pipe.flush()


def read(pipe):
    header = pipe.read(HEADER.size)
    check(len(header) == HEADER.size, "short header")
    magic, op, run, src, dst, tick, n = HEADER.unpack(header)
    check(magic == b"P1" and n <= LIMIT, "invalid frame")
    body = pipe.read(n)
    check(len(body) == n, "short frame")
    return op, run, src, dst, tick, body


def weights(loss):
    exp = np.exp(-0.5 * (loss - loss.min()))
    return exp / exp.sum()


def floats(row):
    return np.asarray(row, dtype=F64).tobytes()


class Client:
    def __init__(self, index, length, run):
        check(0 <= index < N and 0 < length < 65536 and len(run) == 8, "initialization")
        self.index, self.length, self.run = index, length, run
        self.tick = self.old = 0
        self.local = np.zeros(K)
        self.links = np.zeros(N)
        self.roster = np.full((N, K), 1.0 / K)
        self.inbox = {}
        self.pending = None

    def accept(self, op, run, src, dst, tick, body):
        check(run == self.run and dst == self.index and self.tick < self.length,
              "wrong run or endpoint")
        if op == b"M":
            check(0 <= src < N and src != dst, "peer endpoint")
            check(tick > 0 and tick % PERIOD == 0 and tick <= self.tick, "version")
            check(len(body) == K * 8, "snapshot size")
            row = np.frombuffer(body, dtype=F64)
            check(np.isfinite(row).all() and (row >= 0).all() and
                  abs(row.sum() - 1) <= 1e-12, "distribution")
            if tick < self.tick or self.pending is not None:
                self.old += 1
                return []
            check(src not in self.inbox or self.inbox[src] == body, "conflicting snapshot")
            self.inbox[src] = body
            return []
        check(src == HOST and tick == self.tick, "clock or scheduler")
        if op == b"X":
            return self.predict(body)
        check(op == b"Y" and self.pending is not None, "settlement order")
        return self.settle(body)

    def predict(self, body):
        check(self.pending is None and len(body) % K == 0, "prediction order or width")
        x = np.frombuffer(body, dtype=np.uint8).reshape(-1, K) / 2.0
        check((x <= 1).all(), "invalid ternary input")
        if self.tick and self.tick % PERIOD == 0:
            self.roster = None
            if len(self.inbox) == N - 1:
                self.roster = np.zeros((N, K))
                for src, saved in self.inbox.items():
                    self.roster[src] = np.frombuffer(saved, dtype=F64)
            self.inbox.clear()
        me = self.index
        own = weights(self.local)
        available = self.roster is not None
        if available:
            self.roster[me] = own
            votes = x @ self.roster.T
            share = weights(self.links)
            selected = sorted(range(N), key=lambda i: (-share[i], i != me, i))[:2]
            pair = np.zeros(N)
            pair[selected] = share[selected]
            pair /= pair.sum()
            outcomes = [x[:, 0], votes[:, me], votes.mean(axis=1), votes @ share, votes @ pair]
        else:
            votes = None
            outcomes = [x[:, 0]] + [x @ own] * 4
        self.pending = x, votes, outcomes
        return [(b"P", self.tick, bytes([available]) + floats(outcomes[3]))]

    def settle(self, body):
        x, votes, outcomes = self.pending
        y = np.frombuffer(body, dtype=np.uint8)
        check(len(x) == len(y) and (y <= 1).all(), "invalid settlement")
        scores = np.full((5, 2), np.nan)
        if len(y):
            for pos, f in enumerate(outcomes):
                correct = ((f > 0.5 + 1e-12) & (y == 1)) | ((f < 0.5 - 1e-12) & (y == 0))
                scores[pos] = np.mean((f - y)**2), correct.mean()
            self.local += ((x - y[:, None])**2).mean(axis=0)
            if votes is not None:
                self.links += ((votes - y[:, None])**2).mean(axis=0)
        reply = [(b"S", self.tick, floats(scores))]
        self.pending = None
        self.tick += 1
        if self.tick == self.length:
            reply.append((b"F", self.tick, END.pack(self.old) + floats(weights(self.links))))
        elif self.tick % PERIOD == 0:
            reply.append((b"U", self.tick, floats(weights(self.local))))
        return reply


if __name__ == "__main__":
    client = Client(int(sys.argv[1]), int(sys.argv[2]), bytes.fromhex(sys.argv[3]))
    while client.tick < client.length:
        for op, tick, payload in client.accept(*read(sys.stdin.buffer)):
            send(sys.stdout.buffer, op, client.run, client.index, HOST, tick, payload)
