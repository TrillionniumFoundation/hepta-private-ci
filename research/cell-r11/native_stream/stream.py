"""Native execution worker. Its only data input is the alternating stdin protocol."""
import argparse
import collections
import json
import sys
import tempfile
from pathlib import Path

from kernels import CLOCKS, ROLES, build


class Window:
    def __init__(self, f, past, train, gap, n):
        if not (0 <= n < 480 and 0 <= gap <= 4096 and len(train) <= 480
                and set(train) <= {0, 1}):
            raise ValueError("window")
        self.f = f
        self.past = past
        self.author = f["author"](*past)
        self.clocks = [[1024] * p for p in CLOCKS]
        for t, y in enumerate(train):
            self.tick(t, y)
        self.pos = len(train) + gap
        self.n = n
        self.t = 0
        self.total = [0] * 16
        self.recent = [0] * 16
        self.local = [[0] * 16 for _ in range(4)]
        self.ring = collections.deque()
        self.wallet = 1
        self.hits = [0] * 7
        self.pending = None

    def tick(self, pos, y):
        for clock in self.clocks:
            i = pos % len(clock)
            clock[i] = self.f["phase"](clock[i], y)
            assert 0 <= clock[i] <= 2048

    def predict(self, raw):
        if self.pending is not None or not 0 <= raw < 128 or self.t >= 480:
            raise ValueError("predict")
        f = self.f
        if self.t == self.n:
            self.locked = self.total.copy()
            self.gate = f["baseline"](*self.locked[:6])
        bits = [(raw >> i) & 1 for i in range(7)]
        ctx = f["perceive"](*bits)
        assert 0 <= ctx < 4
        phase = [row[self.pos % len(row)] for row in self.clocks]
        votes = bits[:6] + [f["predict"](p, ctx & 1) for p in phase]
        actions = []
        if self.t >= self.n:
            matching = [f["contextual"](x, y) for x, y in zip(self.total, self.local[ctx])]
            rules = [self.total, self.recent, matching, self.locked]
            selected = [f["leader"](*row) for row in rules]
            methods = [f["vote"](i, *votes) for i in selected]
            candidate = f["propose"](self.author, *methods)
            fallback = f["vote"](self.gate, *votes)
            final = f["guard"](self.wallet, candidate, fallback)
            actions = [fallback, final, candidate] + methods
            assert all(a in (0, 1) for a in actions)
        self.pending = ctx, votes, actions
        return [ctx, phase, votes, self.wallet, actions]

    def settle(self, label):
        if self.pending is None or label not in (0, 1):
            raise ValueError("settle")
        ctx, votes, actions = self.pending
        f = self.f
        if actions:
            self.wallet = f["settle"](self.wallet, actions[1], actions[0], label)
            self.hits = [f["reward"](h, x, label) for h, x in zip(self.hits, actions)]
            assert self.wallet >= 0 and self.wallet == 1 + self.hits[1] - self.hits[0]
        self.tick(self.pos, label)
        expired = self.ring.popleft() if len(self.ring) == 32 else [0] * 16
        current = []
        local = self.local[ctx]
        for i, vote in enumerate(votes):
            result = f["update"](self.total[i], local[i], self.recent[i], expired[i], vote, label)
            assert result >= 0
            self.total[i] = result & 1023
            local[i] = (result >> 10) & 1023
            self.recent[i] = (result >> 20) & 1023
            current.append(result >> 30)
        self.ring.append(current)
        self.pending = None
        self.pos += 1
        self.t += 1
        return [self.wallet, self.total, local, self.recent, self.hits]

    def close(self):
        if self.pending is not None or self.t <= self.n:
            raise ValueError("close")
        return [self.f["inherit"](p, h, self.t - self.n - 1)
                for p, h in zip(self.past, self.hits[3:])]


def serve(f):
    past, window, index = None, None, 0
    print("ready", flush=True)
    for line in sys.stdin:
        op, *args = line.split()
        if op == "quit" and not args and window is None:
            return
        if op == "reset" and not args and window is None:
            past, index = [0] * 4, 0
            out = past
        elif op == "open" and window is None and past is not None and index < 6:
            n, gap, history = args
            window = Window(f, past, bytes.fromhex(history), int(gap), int(n))
            out = window.author
        elif op == "see" and window is not None and len(args) == 1:
            out = window.predict(int(args[0]))
        elif op == "label" and window is not None and len(args) == 1:
            out = window.settle(int(args[0]))
        elif op == "close" and window is not None and not args:
            out = past = window.close()
            index += 1
            window = None
        else:
            raise ValueError("protocol")
        print(json.dumps(out, separators=(",", ":")), flush=True)
    raise ValueError("unexpected EOF")


def checks(f):
    # Explicit endpoint cases in addition to the generated per-function checks.
    failures = 0
    w = Window(f, [0] * 4, b"\0", 1, 0)
    def reject(operation, *args):
        nonlocal failures
        try:
            operation(*args)
        except ValueError:
            failures += 1
            return
        raise AssertionError("unrejected protocol violation")
    reject(w.settle, 1)
    reject(w.predict, 128)
    w.predict(0)
    reject(w.predict, 127)
    reject(w.close)
    reject(w.settle, 2)
    w.settle(0)
    reject(w.settle, 0)
    assert failures == 6
    for raw in range(128):
        votes = raw & 63
        assert f["perceive"](*[(raw >> j) & 1 for j in range(7)]) == (
            2 * (raw >> 6) + int(votes.bit_count() + (votes >> 5) >= 4))
    for i in range(16):
        assert f["leader"](*[int(j >= i) for j in range(16)]) == i
    for b in range(481):
        for d in (0, 1):
            for r in (0, 1):
                for y in (0, 1):
                    z = f["guard"](b, d, r)
                    assert z == (d if b else r)
                    updated = f["settle"](b, z, r, y)
                    assert updated == b + (z == y) - (r == y) and updated >= 0
    assert f["update"](1, 1, 32, 0, 0, 0) == -1
    assert f["update"](0, 0, 0, 1, 0, 0) == -1
    assert f["inherit"](5_000_000, 480, 479) == 6_000_000
    assert f["inherit"](0, 2, 0) == -1
    assert f["inherit"](0, 1, 2) == 333333
    assert f["predict"](1024, 1) == 1 and f["predict"](1024, 0) == 0
    assert f["author"](6_000_000, 0, 6_000_000, 1) == 0
    assert set(f) == set(ROLES)


def main():
    if not __debug__:
        raise SystemExit("assertions required")
    parser = argparse.ArgumentParser()
    parser.add_argument("hia", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as d:
        f = build(args.hia, Path(d), args.out)
        checks(f)
        serve(f)


if __name__ == "__main__":
    main()
