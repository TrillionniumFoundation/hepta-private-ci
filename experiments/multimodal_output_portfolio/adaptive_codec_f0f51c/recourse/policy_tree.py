"""Causal two-grant decision trees, finite-action Bellman solution and independent enumeration."""

import itertools
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

A, V = 1, 2
PATHS = ((), (A,), (V,), (A, V), (V, A))
BUDGET = 8
PRICE = 1 / 16384
SCALE = 1 << 44
STATES = tuple(range(4))
READS = ("commit", "one", "flex")


@dataclass(frozen=True, order=True)
class Delivery:
    cost: int
    path: tuple
    source: tuple


def menu():
    rows = []
    for path in PATHS:
        for assignments in itertools.product(range(len(path) + 1), repeat=4):
            cost = 2 * sum(path) + sum(k > 0 for k in assignments)
            if cost <= BUDGET:
                ids = tuple(PATHS.index(path[:i]) for i in assignments)
                rows.append(Delivery(cost, path, ids))
    return tuple(sorted(rows))


MENU = menu()
AT = {path: np.flatnonzero([a.path == path for a in MENU]) for path in PATHS}
FEE = np.asarray([a.cost for a in MENU]) / 128
FROM = np.asarray([a.source for a in MENU])


@dataclass(frozen=True)
class Tree:
    step: int
    read: bool = False
    tails: tuple = ()

    def validate(self, path=()):
        if (
            type(self.step) is not int
            or type(self.read) is not bool
            or type(self.tails) is not tuple
        ):
            raise ValueError("node type")
        if not self.tails:
            if self.read or self.step not in AT[path]:
                raise ValueError("foreign output")
            return
        if (
            self.step not in (A, V)
            or self.step in path
            or len(self.tails) != 1 + int(self.read)
        ):
            raise ValueError("invalid acquisition")
        for t in self.tails:
            if type(t) is not Tree:
                raise ValueError("invalid child")
            t.validate((*path, self.step))

    def run(self, purchase):
        self.validate()
        node = self
        bits = 0
        while node.tails:
            received = purchase(node.step, node.read)
            if node.read:
                if type(received) is not int or received not in (0, 1):
                    raise ValueError("nonbinary message")
                bits += 1
                node = node.tails[received]
            else:
                if received is not None:
                    raise ValueError("unpaid signal")
                node = node.tails[0]
        return node.step, bits

    def record(self):
        return [self.step, self.read, [t.record() for t in self.tails]]


def recover(record):
    def build(blob):
        step, read, children = blob
        return Tree(step, read, tuple(build(t) for t in children))

    rule = build(record)
    rule.validate()
    return rule


def lookup(tree):
    results = []
    for z in STATES:
        path = []

        def get(channel, read, state=z, history=path):
            history.append(channel)
            return int(bool(state & channel)) if read else None

        j, n = tree.run(get)
        if tuple(path) != MENU[j].path:
            raise ArithmeticError("wrong provenance")
        results.append((j, n))
    return np.asarray(results).T


def integer(scores, prob, price):
    if (
        scores.shape != (4, len(MENU))
        or prob.shape != (4,)
        or not np.isfinite(scores).all()
        or np.abs(scores).max() > 1
        or np.min(prob) < 0
        or not np.isclose(prob.sum(), 1, rtol=0, atol=1e-12)
    ):
        raise ValueError("invalid conditional table")
    if not 0 <= price <= 0.1:
        raise ValueError("price")
    return np.rint(scores * SCALE).astype(np.int64), np.rint(
        prob * price * SCALE
    ).astype(np.int64)


def bellman(table, bill, mode):
    if mode not in READS:
        raise ValueError("unknown rule class")
    limit = 1 if mode == "one" else 2

    def go(path, states):
        ids = AT[path]
        gains = table[list(states)][:, ids].sum(0)
        best = int(gains.argmax())
        value = int(gains[best])
        rule = Tree(int(ids[best]))
        if len(path) == limit:
            return value, rule
        for g in (A, V):
            if g in path:
                continue
            new = (*path, g)
            v, child = go(new, states)
            if v > value:
                value, rule = v, Tree(g, False, (child,))
            if mode == "commit":
                continue
            v = -int(bill[list(states)].sum())
            tails = []
            for i in (0, 1):
                subset = tuple(z for z in states if int(bool(z & g)) == i)
                score, next_rule = go(new, subset)
                v += score
                tails.append(next_rule)
            if v > value:
                value, rule = v, Tree(g, True, tuple(tails))
        return value, rule

    return go((), STATES)


@lru_cache(None)
def shapes(mode):
    """Generate partitions of the four states without calling the recursive solver."""
    if mode not in READS:
        raise ValueError("shape class")
    result = [(((), STATES, 0),)]
    for g in (1, 2):
        for bit in range(1 if mode == "commit" else 2):
            # -1 stops after the first grant. 0 or 1 buys the other without/with its bit.
            options = (
                (-1,) if mode == "one" else (-1, 0) if mode == "commit" else (-1, 0, 1)
            )
            for decisions in itertools.product(options, repeat=bit + 1):
                cells = {}
                for z in STATES:
                    a, v = z % 2, z // 2
                    first, second = (a, v) if g == 1 else (v, a)
                    code = first if bit else 0
                    d = decisions[code]
                    path = (g,) if d < 0 else (g, 3 - g)
                    key = (path, code, second if d == 1 else 0, bit + int(d == 1))
                    cells.setdefault(key, []).append(z)
                result.append(
                    tuple((p, tuple(group), k) for (p, _, _, k), group in cells.items())
                )
    return tuple(result)


def enumerate_value(table, bill, mode):
    cache = {}
    best = None
    for form in shapes(mode):
        value = 0
        for path, rows, bits in form:
            key = (path, rows)
            if key not in cache:
                cache[key] = max(sum(int(table[i, j]) for i in rows) for j in AT[path])
            value += cache[key] - bits * sum(int(bill[i]) for i in rows)
        if best is None or value > best:
            best = value
    return best


def optimize(scores, prob, mode="flex", price=PRICE):
    table, bill = integer(scores, prob, price)
    value, tree = bellman(table, bill, mode)
    j, n = lookup(tree)
    verified = enumerate_value(table, bill, mode)
    traced = int(np.sum(table[np.arange(4), j] - bill * n))
    if value != verified or value != traced:
        raise ArithmeticError("independent optimality check")
    return value / SCALE, tree
