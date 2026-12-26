"""Rational parametric columns for the one-picture causal market."""

import itertools
import math
from dataclasses import dataclass
from fractions import Fraction as R
from functools import lru_cache

import reservation as pr

ROOT = ("E", (0,))
LOW, HIGH = 65, 99


def linear_solve(mat, base, direction):
    n = len(mat)
    rows = [
        list(map(R, (*row, p, q)))
        for row, p, q in zip(mat, base, direction, strict=True)
    ]
    for i in range(n):
        pivot = next((j for j in range(i, n) if rows[j][i]), None)
        if pivot is None:
            return None
        rows[i], rows[pivot] = rows[pivot], rows[i]
        value = rows[i][i]
        rows[i] = [entry / value for entry in rows[i]]
        for j in range(n):
            if i == j or not rows[j][i]:
                continue
            factor = rows[j][i]
            rows[j] = [x - factor * y for x, y in zip(rows[j], rows[i], strict=True)]
    return tuple((row[n], row[n + 1]) for row in rows)


def at(pair, c):
    return pair[0] + pair[1] * c


def cut(lo, hi, slope):
    a, b = slope
    if b > 0:
        lo = max(lo, -a / b)
    elif b < 0:
        hi = min(hi, -a / b)
    elif a < 0:
        return hi, lo
    return lo, hi


@dataclass(frozen=True)
class Asset:
    plan: tuple
    pay: tuple
    bill: R
    cost: int


@dataclass
class Segment:
    lo: R
    hi: R
    active: tuple
    allocation: tuple
    price: tuple
    common: tuple

    def point(self, c):
        if not self.lo <= c <= self.hi:
            raise ValueError("outside segment")
        x = tuple(at(pair, c) for pair in self.allocation)
        mu = at(self.price, c)
        nu = at(self.common, c)
        used = sum(a.cost * t for a, t in zip(self.active, x, strict=True))
        if sum(x) != 1 or min(x) < 0 or mu < 0 or used > c or mu * (c - used) != 0:
            raise ArithmeticError("feasibility")
        return x, mu, nu


class Frontier:
    def __init__(self, market, arm):
        if arm not in ("joint", "naive"):
            raise ValueError("planned comparison")
        self.market = market
        self.arm = arm
        self.weights = tuple(R(w, market.mass) for w in market.weights)
        self.by_plan = {}
        self.qp = {}
        self.separations = 0
        self.linear = lru_cache(None)(self.linear)
        self.cross = lru_cache(None)(self.cross)

    def add(self, plan):
        if plan in self.by_plan:
            return
        q, n = self.market.features(plan, int(self.arm != "naive"))
        self.by_plan[plan] = Asset(
            plan,
            tuple(R(t, pr.DEN * self.market.den) for t in q),
            sum(
                w * r / (pr.BIT * pr.DEN) for w, r in zip(self.weights, n, strict=True)
            ),
            pr.valid(self.arm, plan),
        )

    def linear(self, a):
        return sum(w * r for w, r in zip(self.weights, a.pay, strict=True)) - a.bill

    def cross(self, a, b):
        return 2 * sum(
            w * x * y for w, x, y in zip(self.weights, a.pay, b.pay, strict=True)
        )

    def system(self, active, binding):
        key = active, binding
        if key not in self.qp:
            ones = (1,) * len(active)
            cost = tuple(p.cost for p in active)
            mat = []
            for p in active:
                row = [self.cross(p, q) for q in active] + [1]
                if binding:
                    row.append(p.cost)
                mat.append(row)
            mat.append([*ones, 0, 0] if binding else [*ones, 0])
            if binding:
                mat.append([*cost, 0, 0])
            rhs = [self.linear(p) for p in active] + [1] + ([0] if binding else [])
            self.qp[key] = linear_solve(mat, rhs, [0] * (len(rhs) - 1) + [int(binding)])
        return self.qp[key]

    def basis(self, active, binding):
        sol = self.system(active, binding)
        if sol is None:
            return None
        x = sol[: len(active)]
        nu = sol[len(active)]
        mu = sol[-1] if binding else (R(0), R(0))
        lo, hi = R(LOW), R(HIGH)
        for v in (*x, mu):
            lo, hi = cut(lo, hi, v)
            if lo >= hi:
                return None
        if not binding:
            spare = tuple(
                R(i) - sum(a.cost * t[i] for a, t in zip(active, x, strict=True))
                for i in range(2)
            )
            lo, hi = cut(lo, hi, spare)
        if lo >= hi:
            return None
        for a in self.by_plan.values():
            if a in active:
                continue
            slack = tuple(
                nu[i]
                + mu[i] * a.cost
                + sum(self.cross(a, b) * v[i] for b, v in zip(active, x, strict=True))
                - (self.linear(a) if i == 0 else 0)
                for i in range(2)
            )
            lo, hi = cut(lo, hi, slack)
            if lo >= hi:
                return None
        return Segment(lo, hi, active, x, mu, nu)

    def pieces(self):
        segments = []
        pool = list(self.by_plan.values())
        for size in range(1, min(len(pool), 6) + 1):
            for subset in itertools.combinations(pool, size):
                for binding in (True, False):
                    if binding and len({a.cost for a in subset}) == 1:
                        continue
                    segment = self.basis(subset, binding)
                    if segment is not None:
                        segments.append(segment)
        c = R(LOW)
        cover = []
        while c < HIGH:
            options = [s for s in segments if s.lo <= c < s.hi]
            if not options:
                raise ArithmeticError(("incomplete intervals", c, len(pool)))
            best = max(options, key=lambda s: (s.hi, -len(s.active)))
            best.lo = c
            c = best.hi
            cover.append(best)
        return cover

    def state(self, segment, c):
        x, mu, nu = segment.point(c)
        q = tuple(
            sum(t * a.pay[z] for a, t in zip(segment.active, x, strict=True))
            for z in range(4)
        )
        bill = sum(t * a.bill for a, t in zip(segment.active, x, strict=True))
        h = sum(w * y * (1 - y) for w, y in zip(self.weights, q, strict=True)) - bill
        if h != nu + c * mu + sum(
            w * y * y for w, y in zip(self.weights, q, strict=True)
        ):
            raise ArithmeticError("support identity")
        return x, q, h, mu, nu

    def violation(self, segment, c):
        _, q, _, mu, nu = self.state(segment, c)
        scale = math.lcm(*(x.denominator for x in q))
        m = self.market
        coeff = [
            w * (scale - 2 * int(x * scale)) for w, x in zip(m.weights, q, strict=True)
        ]
        charge = [w * m.fee * scale for w in m.weights]
        options = pr.price_tree(m, self.arm, coeff, charge)
        unit = m.mass * scale * pr.DEN * m.den
        diff, plan = max(
            (R(value, unit) - mu * cost - nu, p) for cost, (value, p) in options.items()
        )
        self.separations += 1
        if diff < 0:
            raise ArithmeticError("a support point must reach equality")
        return diff, plan

    def solve(self):
        self.add(ROOT)
        for _ in range(24):
            cover = self.pieces()
            rivals = set()
            for seg in cover:
                for c in (seg.lo, seg.hi):
                    diff, p = self.violation(seg, c)
                    if diff > 0:
                        if p in self.by_plan:
                            raise ArithmeticError("restricted master")
                        rivals.add(p)
            if not rivals:
                for left, right in itertools.pairwise(cover):
                    if (
                        left.hi != right.lo
                        or self.state(left, left.hi)[2]
                        != self.state(right, right.lo)[2]
                    ):
                        raise ArithmeticError("discontinuous efficient frontier")
                return cover
            for plan in sorted(rivals):
                self.add(plan)
        raise ArithmeticError("unresolved pricing")
