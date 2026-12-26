"""Exact first-purchase comparisons at dyadic values of exp(4 * per_credit_price)."""

import hashlib
import itertools
import json
import math
from fractions import Fraction

import numpy as np
import recursive_value as rv
from policy_tree import AT, FROM, MENU, PRICE, STATES, shapes

COST = tuple(item.cost for item in MENU)
GROUPS = tuple(form for form in shapes("flex") if form[0][0])
D = 1 << 36
CAP = D + D // 16
BILL = Fraction(PRICE)
if BILL != Fraction(1, 16384) or max(COST) != 8 or len(GROUPS) != 24:
    raise ValueError("contract")


def moment(law, grades):
    chosen = grades[:, FROM, np.arange(4)]
    reward = chosen.sum(2) / 8 + chosen.min(2) / 2
    t = rv.estimate(law, -np.expm1(-4 * reward) / 4)
    return t.mass, 1 - 4 * t.q


def numerators(seq):
    forms = [float(x).as_integer_ratio() for x in seq]
    denom = max(k for _, k in forms)
    if not all(denom % k == 0 for _, k in forms):
        raise ArithmeticError("not dyadic")
    return [i * (denom // k) for i, k in forms], denom


def shapes_best(rows, bills):
    cache = {}
    values = []
    for form in GROUPS:
        score = 0
        for path, states, bits in form:
            key = path, states
            if key not in cache:
                cache[key] = max(sum(rows[i][j] for i in states) for j in AT[path])
            score += cache[key] - bits * sum(bills[i] for i in states)
        values.append(score)
    return max(values)


class Entry:
    def __init__(self, mass, moments):
        if (
            mass.shape != (4,)
            or moments.shape != (4, len(MENU))
            or np.min(mass) <= 0
            or np.min(moments) <= 0
            or np.max(moments) > 1
        ):
            raise ValueError("require positive training cells")
        self.weights, _ = numerators(mass)
        values, denom = numerators(moments.flatten())
        self.unit = denom * D**8
        self.values = [values[i * len(MENU) : (i + 1) * len(MENU)] for i in STATES]
        self.den = 16 * self.unit**2 * sum(self.weights)
        self.bill = [w * (16 * self.unit**2 // BILL.denominator) for w in self.weights]
        self.memo = {}
        self.input = hashlib.sha256(
            json.dumps([self.weights, denom, self.values]).encode()
        ).hexdigest()

    def margin(self, n):
        if type(n) is not int or not D <= n <= CAP:
            raise ValueError("price domain")
        if n not in self.memo:
            scale = [n**j * D ** (8 - j) for j in range(9)]
            det = []
            mix = []
            for weight, m in zip(self.weights, self.values, strict=True):
                base = m[0] * scale[0]
                words = [v * scale[k] for v, k in zip(m, COST, strict=True)]
                # T(q)-T(q0) and (1-2q0)(q-q0), in a common integer unit.
                det.append(
                    [weight * (base - x) * (2 * self.unit + base + x) for x in words]
                )
                mix.append(
                    [2 * weight * (base - x) * (self.unit + base) for x in words]
                )
            answer = (shapes_best(det, self.bill), shapes_best(mix, self.bill))
            if any(type(x) is not int for x in answer) or answer[0] > answer[1]:
                raise ArithmeticError("tangent")
            self.memo[n] = answer
        return self.memo[n]

    def boundary(self, j):
        lo, hi = D, CAP
        if self.margin(lo)[j] <= 0:
            label = "never"
            hi = lo
        elif self.margin(hi)[j] > 0:
            label = "beyond"
            lo = hi
        else:
            label = "switch"
            while hi - lo > 1:
                mid = (hi + lo) // 2
                if self.margin(mid)[j] > 0:
                    lo = mid
                else:
                    hi = mid
            if not (self.margin(lo)[j] > 0 >= self.margin(hi)[j] and hi - lo == 1):
                raise ArithmeticError("not adjacent")
        return {
            "status": label,
            "bounds": [lo, hi],
            "relative": [32 * math.log(x / D) for x in (lo, hi)],
            "end_signs": [
                (self.margin(x)[j] > 0) - (self.margin(x)[j] < 0) for x in (lo, hi)
            ],
            "free_gain": self.margin(D)[j] / self.den,
        }

    def audit(self):
        left, right = standard_price()
        bounds = [self.boundary(j) for j in range(2)]
        if bounds[0]["bounds"][0] > bounds[1]["bounds"][1]:
            raise ArithmeticError("private price below deterministic")
        for i, b in enumerate(bounds):
            assert self.margin(left)[i] >= self.margin(right)[i]
            b["nominal_bounds"] = [self.margin(v)[i] / self.den for v in (right, left)]
            if self.margin(left)[i] > 0 >= self.margin(right)[i]:
                raise ArithmeticError("ambiguous nominal sign")
            b["nominal_enter"] = self.margin(left)[i] > 0
        for i in (0, 1):
            v = [self.margin(n)[i] for n in sorted(self.memo)]
            if any(a <= b for a, b in itertools.pairwise(v)):
                raise ArithmeticError("lost strict monotonicity")
        return {
            "input": self.input,
            "evaluated": len(self.memo),
            "pure": bounds[0],
            "private": bounds[1],
        }


def standard_price():
    x = Fraction(1, 32)
    a = sum(x**i / math.factorial(i) for i in range(12))
    b = a + x**12 / math.factorial(12) / (1 - x / 13)
    lo = (a * D).__floor__()
    hi = (b * D).__ceil__()
    assert hi - lo == 1
    return lo, hi
