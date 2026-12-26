"""Root-contingent allocations, one selected generator, common outage rate, shared credits."""

from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache

import numpy as np
from policy_tree import MENU, PRICE, Tree, bellman, lookup, recover

ARMS = ("S", "E", "M", "P", "G")
TASKS = ("S", "C", "R", "N", "T", "SN", "ST")
BILL = np.array([a.cost for a in MENU])
CAP = 1.5
UNIT = 1 << 32
STOP = Tree(0)
BUY = Tree(1, False, (Tree(5),))
if MENU[5].cost != 3 or MENU[5].path != (1,) or MENU[5].source != (1, 0, 0, 0):
    raise ArithmeticError("reference action changed")


def design(task):
    if task not in TASKS:
        raise ValueError("task")
    return (
        ARMS[:1] if task.startswith("S") else ARMS,
        "commit" if task == "C" else "flex",
        {"N": 0.0, "T": 0.25, "SN": 0.0, "ST": 0.25}.get(task),
    )


@lru_cache(None)
def route(tree):
    action, read = lookup(tree)
    action.setflags(write=False)
    read.setflags(write=False)
    return action, read


@dataclass(frozen=True)
class Asset:
    root: int
    arm: str
    tree: Tree

    def validate(self, task):
        arms, mode, _ = design(task)
        if (
            type(self.root) is not int
            or not 0 <= self.root < 4
            or self.arm not in arms
            or type(self.tree) is not Tree
        ):
            raise ValueError("invalid asset")
        self.tree.validate()
        _, bits = route(self.tree)
        if mode == "commit" and bits.any():
            raise ValueError("paid read in commitment strategy")


def reference():
    return {Asset(b, "S", tree): UNIT // 2 for b in range(4) for tree in (STOP, BUY)}


def record(alloc):
    return [
        [a.root, a.arm, a.tree.record(), w]
        for a, w in sorted(
            alloc.items(),
            key=lambda r: (r[0].root, ARMS.index(r[0].arm), r[0].tree.record()),
        )
    ]


def decode(rows, task):
    result = {}
    mass = [0] * 4
    for root, arm, t, k in rows:
        a = Asset(root, arm, recover(t))
        a.validate(task)
        if type(k) is not int or not 0 < k <= UNIT or a in result:
            raise ValueError("invalid lottery")
        mass[root] += k
        result[a] = k
    if mass != [UNIT] * 4:
        raise ValueError("sum of weights")
    return result


def features(asset, q, cond):
    b = asset.root
    a, n = route(asset.tree)
    return np.r_[
        q[asset.arm][b, np.arange(4), a],
        q[asset.arm][b, :, 0],
        cond[b] @ n,
        cond[b] @ BILL[a],
    ]


def polynomial(v, prob, cond):
    s = v[:, :4]
    d = v[:, 4:8] - s
    h = np.stack(
        (
            (cond * (s - s * s)).sum(1) - PRICE * v[:, 8],
            (cond * (d - 2 * s * d)).sum(1) + PRICE * v[:, 8],
            -(cond * d * d).sum(1),
        ),
        axis=0,
    )
    out = np.zeros(5)
    out[:3] = h @ prob
    for i in range(3):
        out[i : i + 3] -= h @ (prob * h[i])
    return out


def worst(coef, p=None):
    if p is not None:
        return float(np.polynomial.polynomial.polyval(p, coef)), float(p)
    derivative = np.polynomial.polynomial.polyder(coef)
    roots = np.polynomial.polynomial.polyroots(derivative)
    candidates = [
        0.0,
        1.0,
        *(float(r.real) for r in roots if abs(r.imag) < 1e-7 and 0 < r.real < 1),
    ]
    return min(
        (float(np.polynomial.polynomial.polyval(u, coef)), u) for u in candidates
    )


class Book:
    def __init__(self, mass, q):
        if (
            mass.shape != (4, 4)
            or not np.isfinite(mass).all()
            or mass.min() < 0
            or mass.sum(1).min() <= 0
            or set(q) != set(ARMS)
            or any(
                x.shape != (4, 4, len(MENU))
                or not np.isfinite(x).all()
                or x.min() < -0.073
                or x.max() > 0.25
                for x in q.values()
            )
        ):
            raise ValueError("bad asset table")
        self.mass = mass.copy()
        self.prob = mass.sum(1) / mass.sum()
        self.cond = mass / mass.sum(1, keepdims=True)
        self.q = {k: v.copy() for k, v in q.items()}
        self.cache = {}
        self.base = self.value(reference())

    def feature(self, a):
        if a not in self.cache:
            self.cache[a] = features(a, self.q, self.cond)
        return self.cache[a]

    def aggregate(self, allocation, den=UNIT):
        mat = np.zeros((4, 10))
        for a, v in allocation.items():
            mat[a.root] += self.feature(a) * (v / den)
        return mat

    def value(self, allocation):
        return polynomial(self.aggregate(allocation), self.prob, self.cond)

    def credit(self, allocation):
        return float(self.prob @ self.aggregate(allocation)[:, 9])

    def exact_cost(self, allocation):
        counts = np.zeros((4, 4), dtype=np.int64)
        for a, n in allocation.items():
            counts[a.root] += n * BILL[route(a.tree)[0]]
        mass = [F(float(v)) for v in self.mass.flat]
        return sum(x * int(k) for x, k in zip(mass, counts.flat, strict=True)) / (
            sum(mass) * UNIT
        )

    def cut(self, y, p):
        q = (1 - p) * y[:, :4] + p * y[:, 4:8]
        h = (self.cond * (q - q * q)).sum(1) - (1 - p) * PRICE * y[:, 8]
        alpha = self.prob * (1 - 2 * h)
        slope = alpha[:, None] * self.cond * (1 - 2 * q)
        g = np.column_stack(
            ((1 - p) * slope, p * slope, -(1 - p) * PRICE * alpha, np.zeros(4))
        )
        c = float(
            self.prob @ (h * h)
            + alpha @ (self.cond * q * q).sum(1)
            - np.polynomial.polynomial.polyval(p, self.base)
        )
        anchor = {"p": p, "inner": q.tolist(), "outer": h.tolist()}
        return c, g, anchor

    def price(self, task, g, mu):
        arms, mode, _ = design(task)
        # This is only the proposal oracle. The certificate prices exact, unrounded columns.
        best = []
        coeff = g.copy()
        coeff[:, 9] -= mu * self.prob
        for b, row in enumerate(coeff):
            winner = None
            for arm in arms:
                score = (
                    row[:4, None] * self.q[arm][b]
                    + row[9] * self.cond[b, :, None] * BILL
                )
                fee = -row[8] * self.cond[b]
                factor = (1 << 51) / max(1.0, np.max(abs(score)), np.max(abs(fee)))
                _, tree = bellman(
                    np.rint(score * factor).astype(np.int64),
                    np.rint(fee * factor).astype(np.int64),
                    mode,
                )
                a = Asset(b, arm, tree)
                v = float(row @ self.feature(a))
                if winner is None or v > winner[0]:
                    winner = (v, a)
            best.append(winner)
        return best
