"""Exact private-strategy portfolios on finite two-purchase trees."""

from dataclasses import dataclass
from fractions import Fraction as F
from itertools import combinations
from math import lcm

import numpy as np
from policy_tree import (
    MENU,
    PRICE,
    READS,
    STATES,
    Tree,
    bellman,
    enumerate_value,
    lookup,
)

ZERO = F(0)
ONE = F(1)


def rational(x):
    if isinstance(x, (int, F)):
        return F(x)
    return F.from_float(float(x))


def common(row):
    return lcm(*(v.denominator for v in row))


def scale(x, unit):
    num, left = divmod(x.numerator * unit, x.denominator)
    if left:
        raise ArithmeticError("nonintegral scaling")
    return num


def dot(x, y):
    return sum((a * b for a, b in zip(x, y, strict=True)), ZERO)


def diff(x, y):
    return tuple(a - b for a, b in zip(x, y, strict=True))


def bary(w, vectors):
    return tuple(dot(w, row) for row in zip(*vectors, strict=True))


@dataclass(frozen=True)
class Column:
    tree: Tree
    q: tuple
    n: F


@dataclass(frozen=True)
class Solution:
    support: tuple
    weight: tuple
    q: tuple
    n: F
    h: F


def interpolate(p, support, weight, chi, price):
    if (
        not weight
        or min(weight) < 0
        or sum(weight) != ONE
        or len(support) != len(weight)
    ):
        raise ValueError("invalid strategy mixture")
    q = bary(weight, (v.q for v in support))
    n = dot(weight, (v.n for v in support))
    h = dot(p, (t - chi * t * t for t in q)) - price * n
    return Solution(support, weight, q, n, h)


class Market:
    """A root normalized exactly. All action, fee and signal values are rational."""

    def __init__(self, mass, scores, mode="flex", chi=1, price=PRICE):
        m = tuple(rational(v) for v in mass)
        if len(m) != len(STATES) or min(m) < 0 or sum(m) <= 0:
            raise ValueError("invalid root")
        self.p = tuple(v / sum(m) for v in m)
        self.chi = rational(chi)
        self.price = rational(price)
        if (
            mode not in READS
            or self.chi not in (ZERO, ONE)
            or not 0 <= self.price <= rational(0.1)
        ):
            raise ValueError("unsupported preferences")
        self.mode = mode
        self.q = tuple(tuple(rational(v) for v in row) for row in scores)
        if len(self.q) != len(m) or any(
            len(row) != len(MENU) or min(row) < F(-73, 1000) or max(row) > F(1, 4)
            for row in self.q
        ):
            raise ValueError("invalid utilities")
        self.ds = common(x for row in self.q for x in row)
        self.I = np.array(
            [[scale(x, self.ds) for x in row] for row in self.q], dtype=object
        )

    def column(self, tree):
        j, n = lookup(tree)
        return Column(
            tree,
            tuple(row[a] for row, a in zip(self.q, j, strict=True)),
            dot(self.p, map(int, n)),
        )

    def linear(self, center=None):
        # No center asks for the best deterministic rule under the original curvature.
        if center is None:
            value = self.ds * self.I - int(self.chi) * self.I * self.I
            coef = tuple(x / self.ds**2 for x in self.p)
        else:
            value = self.I
            coef = tuple(
                x * (1 - 2 * self.chi * y) / self.ds
                for x, y in zip(self.p, center, strict=True)
            )
        costs = tuple(x * self.price for x in self.p)
        unit = common(coef + costs)
        points = value * np.array([scale(x, unit) for x in coef], dtype=object)[:, None]
        bill = np.array([scale(x, unit) for x in costs], dtype=object)
        score, tree = bellman(points, bill, self.mode)
        if score != enumerate_value(points, bill, self.mode):
            raise ArithmeticError("shape optimum differs")
        col = self.column(tree)
        if center is None:
            target = self.mix((col,), (ONE,)).h
        else:
            target = self.tangent(center, col)
        if F(score, unit) != target:
            raise ArithmeticError("path trace differs")
        return col

    def mix(self, support, weight):
        return interpolate(self.p, support, weight, self.chi, self.price)

    def tangent(self, center, col):
        return (
            dot(
                self.p,
                (
                    (1 - 2 * self.chi * t) * u
                    for t, u in zip(center, col.q, strict=True)
                ),
            )
            - self.price * col.n
        )

    def gap(self, trial, col):
        return self.tangent(trial.q, col) - self.tangent(trial.q, trial)


def linear_system(a, b):
    n = len(b)
    work = [list(row) + [r] for row, r in zip(a, b, strict=True)]
    for i in range(n):
        pivot = next((j for j in range(i, n) if work[j][i]), None)
        if pivot is None:
            return None
        work[i], work[pivot] = work[pivot], work[i]
        v = work[i][i]
        work[i] = [x / v for x in work[i]]
        for j in range(n):
            if j != i and work[j][i]:
                factor = work[j][i]
                work[j] = [
                    x - factor * y for x, y in zip(work[j], work[i], strict=True)
                ]
    return tuple(row[-1] for row in work)


def correct(market, last, entering):
    """Restricted simplex QP. A strictly improving optimum must use the new vertex."""
    candidates = last.support + (entering,)
    for count in range(min(len(last.support), len(STATES)), -1, -1):
        for keep in combinations(last.support, count):
            vectors = tuple(diff(v.q, entering.q) for v in keep)
            matrix = [
                [
                    2
                    * market.chi
                    * dot(market.p, (x * y for x, y in zip(row, col, strict=True)))
                    for row in vectors
                ]
                for col in vectors
            ]
            rhs = [
                market.tangent(entering.q, t) - market.tangent(entering.q, entering)
                for t in keep
            ]
            w = linear_system(matrix, rhs)
            if w is None or any(x <= 0 for x in w) or sum(w) >= ONE:
                continue
            trial = market.mix(keep + (entering,), w + (ONE - sum(w),))
            if all(market.gap(trial, t) <= 0 for t in candidates):
                if trial.h <= last.h:
                    raise ArithmeticError("no improvement")
                return trial
    raise ArithmeticError("incomplete active face enumeration")


def optimize(market):
    first = market.mix((market.linear(),), (ONE,))
    trial = first
    gaps = []
    while True:
        entering = market.linear(trial.q)
        gap = market.gap(trial, entering)
        if gap < ZERO or any(market.gap(trial, t) != ZERO for t in trial.support):
            raise ArithmeticError("failed support check")
        gaps.append(gap)
        if gap == ZERO:
            break
        trial = correct(market, trial, entering)
        if trial.h > first.h + gaps[0]:
            raise ArithmeticError("tangent bound failed")
    return first, trial, tuple(gaps)


def global_value(table, mode="flex", chi=1, price=PRICE):
    chi = rational(chi)
    roots = []
    mass = tuple(sum(map(rational, row)) for row in table.mass)
    if len(mass) != 4 or min(mass) <= 0:
        raise ValueError("missing root")
    prior = tuple(t / sum(mass) for t in mass)
    for p, q in zip(table.mass, table.q, strict=True):
        market = Market(p, q, mode, chi, price)
        roots.append(optimize(market))

    def total(i):
        return dot(prior, (r[i].h - chi * r[i].h ** 2 for r in roots))

    return total(0), total(1), tuple(roots)
