"""Check a finite policy against the whole causal strategy space using rational arithmetic."""

import heapq
import itertools
import math
from fractions import Fraction as F

import numpy as np
from exact import common, scale
from policy_tree import MENU, PRICE, bellman, enumerate_value, lookup

from market_joint import ARMS, CAP, UNIT, decode, design, reference

ONE = F(1)
ZERO = F(0)
DISPLAY = 10**15


def q(x):
    if type(x) not in (int, float) or not math.isfinite(x):
        raise ValueError("expected a finite number")
    return F(x)


def evaluate(coef, t):
    return sum(v * t**i for i, v in enumerate(coef))


def subdivide(b):
    left = [b[0]]
    right = [b[-1]]
    while len(b) > 1:
        b = [(x + y) / 2 for x, y in itertools.pairwise(b)]
        left.append(b[0])
        right.append(b[-1])
    return left, right[::-1]


def minimum(c, tol=F(1, 10**13)):
    if len(c) != 5 or any(not isinstance(x, F) for x in c) or tol <= 0:
        raise ValueError("quartic")
    b = [
        sum(c[j] * F(math.comb(i, j), math.comb(4, j)) for j in range(i + 1))
        for i in range(5)
    ]
    heap = [(min(b), ZERO, ONE, b)]
    best = min((b[0], ZERO), (b[-1], ONE))
    for n in range(4097):
        if best[0] - heap[0][0] <= tol:
            return heap[0][0], *best, n
        _, lo, hi, t = heapq.heappop(heap)
        mid = (lo + hi) / 2
        x, y = subdivide(t)
        best = min(best, (x[-1], mid))
        heapq.heappush(heap, (min(x), lo, mid, x))
        heapq.heappush(heap, (min(y), mid, hi, y))
    raise ArithmeticError("interval subdivision")


class Auditor:
    def __init__(self, book):
        m = [[F(float(x)) for x in row] for row in book.mass]
        total = sum(map(sum, m))
        self.mass = [[x / total for x in row] for row in m]
        self.p = list(map(sum, self.mass))
        self.u = {
            k: [[[F(float(x)) for x in row] for row in z] for z in book.q[k]]
            for k in ARMS
        }
        self.base, cost = self.curve(reference())
        if cost != F(CAP):
            raise ValueError("reference bill")

    def curve(self, lottery):
        out = [ZERO] * 5
        credit = ZERO
        for b in range(4):
            rows = [
                (self.u[a.arm][b], F(k, UNIT), lookup(a.tree))
                for a, k in lottery.items()
                if a.root == b
            ]
            h = [ZERO] * 3
            for z, m in enumerate(self.mass[b]):
                s = t = n = cost = ZERO
                for u, w, (act, bits) in rows:
                    j = act[z]
                    s += w * u[z][j]
                    t += w * u[z][0]
                    n += w * int(bits[z])
                    cost += w * MENU[j].cost
                credit += m * cost
                diff = t - s
                h[0] += m * (s - s * s - F(PRICE) * n)
                h[1] += m * (diff * (1 - 2 * s) + F(PRICE) * n)
                h[2] -= m * diff**2
            for i, a in enumerate(h):
                out[i] += a
                for j, v in enumerate(h):
                    out[i + j] -= a * v / self.p[b]
        return out, credit

    def upper(self, dual, task):
        arms, mode, point = design(task)
        mu = q(dual["mu"])
        cuts = dual["cuts"]
        w = [q(row["alpha"]) for row in cuts]
        if mu < 0 or not w or min(w) <= 0:
            raise ValueError("dual sign")
        const = mu * F(CAP)
        normal = [[ZERO] * 4 for _ in range(4)]
        early = [[ZERO] * 4 for _ in range(4)]
        bill = [[ZERO] * 4 for _ in range(4)]
        for raw, row in zip(w, cuts, strict=True):
            alpha = raw / sum(w)
            p = q(row["p"])
            if not 0 <= p <= 1 or (point is not None and p != F(point)):
                raise ValueError("foreign scenario")
            if len(row["outer"]) != 4 or len(row["inner"]) != 4:
                raise ValueError("dimension")
            const -= alpha * evaluate(self.base, p)
            for b, h0 in enumerate(row["outer"]):
                h = q(h0)
                if h > F(1, 2) or len(row["inner"][b]) != 4:
                    raise ValueError("invalid outer tangent")
                const += alpha * self.p[b] * h * h
                for z, m in enumerate(self.mass[b]):
                    v = q(row["inner"][b][z])
                    factor = m * alpha * (1 - 2 * h)
                    const += factor * v * v
                    normal[b][z] += factor * (1 - p) * (1 - 2 * v)
                    early[b][z] += factor * p * (1 - 2 * v)
                    bill[b][z] += factor * (1 - p) * F(PRICE)
        for b in range(4):
            candidates = []
            for arm in arms:
                gains = []
                for z, utilities in enumerate(self.u[arm][b]):
                    gains.append(
                        [
                            normal[b][z] * v
                            + early[b][z] * utilities[0]
                            - mu * self.mass[b][z] * MENU[j].cost
                            for j, v in enumerate(utilities)
                        ]
                    )
                denom = common([v for row in gains for v in row] + bill[b])
                tab = np.array(
                    [[scale(x, denom) for x in row] for row in gains], dtype=object
                )
                bit = np.array([scale(x, denom) for x in bill[b]], dtype=object)
                a, tree = bellman(tab, bit, mode)
                j, n = lookup(tree)
                if a != enumerate_value(tab, bit, mode) or a != sum(
                    tab[z, j[z]] - bit[z] * int(n[z]) for z in range(4)
                ):
                    raise ArithmeticError("column pricing")
                candidates.append(F(a, denom))
            const += max(candidates)
        return const

    def assess(self, result, tol=F(1, 10**8)):
        task = result["task"]
        _, _, point = design(task)
        deploy = decode(result["lottery"], task)
        coef, cost = self.curve(deploy)
        if cost > F(CAP):
            raise ValueError("overspend")
        c = [a - b for a, b in zip(coef, self.base, strict=True)]
        if point is None:
            low, value, p, n = minimum(c)
        else:
            p = F(point)
            n = 0
            low = value = evaluate(c, p)
        upper = self.upper(result["dual"], task)
        if upper < low or upper - low > tol:
            raise ArithmeticError(f"bound [{float(low)}, {float(upper)}]")
        if value != evaluate(c, p) or low > value:
            raise ArithmeticError("witness")
        return {
            "lower_scaled": math.floor(low * DISPLAY),
            "upper_scaled": math.ceil(upper * DISPLAY),
            "scale": DISPLAY,
            "gap": float(upper - low),
            "near_worst_p": float(p),
            "subdivisions": n,
            "witness_value": float(value),
            "credit": float(cost),
            "coefficients": [float(v) for v in c],
        }
