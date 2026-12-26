"""Exact linear pricing of a causal tree with a fallback at every paid attempt."""

from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache

import numpy as np
from policy_tree import AT, MENU, PATHS

CAPS = (17, 34, 51, 65, 82, 99)
LIMIT = 51
MODES = "ELZB"
STATES = tuple(range(4))
BIT = 16384
DEN = 64
PRICES = (128, 256, 1024)
ARMS = ("joint", "now", "early", "bare", "commit", "naive", "supervised", "fixed")
COSTS = tuple(a.cost for a in MENU)


def family(arm):
    if arm not in ARMS:
        raise ValueError("unknown arm")
    return {"supervised": "HS", "fixed": "FE"}.get(arm, "HE")


def allowed(arm):
    family(arm)
    return {"early": "EZB", "bare": "ZB"}.get(arm, MODES)


def reserve(mode, path):
    return 17 * (1 + len(path)) + 48 * int(mode == "E" or (mode == "L" and 2 in path))


def parse(blob):
    if not isinstance(blob, (tuple, list)) or len(blob) != 2:
        raise ValueError("plan")
    mode, tree = blob

    def make(node):
        if not isinstance(node, (list, tuple)) or not node:
            raise ValueError("empty action")
        if len(node) == 1:
            return tuple(node)
        return (*node[:3], *(make(t) for t in node[3:]))

    return mode, make(tree)


@lru_cache(None)
def valid(arm, plan):
    mode, tree = plan
    if mode not in tuple(allowed(arm)):
        raise ValueError("mode")

    def check(j, path, debit=0):
        if (
            type(j) is not int
            or not 0 <= j < len(MENU)
            or MENU[j].path != path
            or COSTS[j] + debit > 8
        ):
            raise ValueError("delivery outside paid support")

    def go(t, path):
        if len(t) == 1:
            check(t[0], path)
            return reserve(mode, path)
        if len(t) < 4:
            raise ValueError("tree size")
        g, read, fallback, *branches = t
        if (
            arm == "now"
            or type(g) is not int
            or g not in (1, 2)
            or g in path
            or type(read) is not bool
            or (arm == "commit" and read)
            or len(branches) != 1 + int(read)
        ):
            raise ValueError("illegal query")
        check(fallback, path, 2 * g)
        return max(go(child, (*path, g)) for child in branches)

    return go(tree, ())


@dataclass(frozen=True)
class Outcome:
    prob: int
    j: int
    failed: int
    bits: int
    sent: int


@lru_cache(maxsize=20000)
def trace(plan, z, hazard=1):
    if hazard not in (0, 1) or z not in STATES:
        raise ValueError("law")
    mode, t = plan
    alive = DEN
    path = ()
    bits = 0
    outcomes = []
    while len(t) > 1:
        g, read, fallback, *children = t
        lost = alive * hazard // 8
        if lost:
            outcomes.append(Outcome(lost, fallback, g, bits, reserve(mode, path) + 1))
        alive -= lost
        bits += int(read)
        path = (*path, g)
        branch = int(read and (z & g) != 0)
        t = children[branch]
    outcomes.append(Outcome(alive, t[0], 0, bits, reserve(mode, path)))
    if sum(x.prob for x in outcomes) != DEN:
        raise ArithmeticError("lost probability")
    return tuple(outcomes)


def dyadic(array):
    a = np.asarray(array)
    if not np.isfinite(a).all():
        raise ValueError("nonfinite moment")
    entries = [float(v).as_integer_ratio() for v in a.ravel()]
    common = max(d for _, d in entries)
    return np.array([x * (common // d) for x, d in entries], dtype=object).reshape(
        a.shape
    ), common


class Market:
    def __init__(self, moments, mass, factors):
        if (
            set(moments) != set(MODES)
            or np.asarray(mass).shape != (4,)
            or np.min(mass) <= 0
            or len(factors) != 9
            or factors[0] != 1
        ):
            raise ValueError("initial market")
        values = np.stack([moments[k] for k in MODES])
        if (
            values.shape != (4, 4, len(MENU))
            or np.min(values) <= 0
            or np.max(values) > 1
        ):
            raise ValueError("moments")
        raw, d = dyadic(values)
        fees, f = dyadic(factors)
        weights, _ = dyadic(mass)
        self.weights = tuple(weights.tolist())
        self.mass = sum(self.weights)
        self.den = 4 * d * f
        if self.den % BIT:
            raise ValueError("inexact bit fee")
        self.fee = self.den // BIT
        self.pay = {}
        for i, mode in enumerate(MODES):
            self.pay[mode] = tuple(
                tuple(
                    tuple(
                        d * f - raw[i, z, j] * fees[c + 2 * g]
                        if c + 2 * g <= 8
                        else None
                        for j, c in enumerate(COSTS)
                    )
                    for z in STATES
                )
                for g in (0, 1, 2)
            )

    def features(self, plan, hazard):
        q = []
        bits = []
        for z in STATES:
            events = trace(plan, z, hazard)
            q.append(sum(o.prob * self.pay[plan[0]][o.failed][z][o.j] for o in events))
            bits.append(sum(o.prob * o.bits for o in events))
        return tuple(q), tuple(bits)


@lru_cache(None)
def permitted(path, failed):
    return tuple(int(j) for j in AT[path] if COSTS[j] + 2 * failed <= 8)


def price_tree(market, arm, coeff, charge):
    """Maximize a linear functional at each hard reservation level, without enumerating trees."""
    answers = {}
    hazard = int(arm != "naive")
    for mode in allowed(arm):
        pay = market.pay[mode]

        @lru_cache(None)
        def terminal(path, states, failed, pay=pay):
            if not hazard and failed:
                # The no-outage planner must still designate a legal backup.
                def objective(j):
                    return sum(
                        market.weights[z]
                        * pay[failed][z][j]
                        * (market.den - pay[failed][z][j])
                        for z in states
                    )
            else:

                def objective(j):
                    return sum(coeff[z] * pay[failed][z][j] for z in states)

            value, j = max((objective(j), -j) for j in permitted(path, failed))
            return value, -j

        @lru_cache(None)
        def go(path, states, cap, mode=mode, terminal=terminal):
            score, j = terminal(path, states, 0)
            best = score * DEN
            tree = (j,)
            if arm == "now" or len(path) == 2:
                return best, tree
            for g in (1, 2):
                more = (*path, g)
                if g in path or reserve(mode, more) > cap:
                    continue
                fail, f = terminal(path, states, g)
                for read in (False, True) if arm != "commit" else (False,):
                    subsets = (
                        tuple(
                            tuple(z for z in states if int(bool(z & g)) == bit)
                            for bit in (0, 1)
                        )
                        if read
                        else (states,)
                    )
                    children = tuple(go(more, subset, cap) for subset in subsets)
                    bit_bill = DEN * sum(charge[z] for z in states) if read else 0
                    success = sum(v for v, _ in children) - bit_bill
                    score = 8 * hazard * fail + (8 - hazard) * success // 8
                    if score > best:
                        best, tree = score, (g, read, f, *(t for _, t in children))
            return best, tree

        for cap in sorted({reserve(mode, path) for path in PATHS}):
            value, tree = go((), STATES, cap)
            plan = mode, tree
            used = valid(arm, plan)
            if used > cap:
                raise ArithmeticError("reservation")
            if used not in answers or answers[used][0] < value:
                answers[used] = value, plan
        go.cache_clear()
        terminal.cache_clear()
    return answers


def atom(market, arm, point, scale):
    coeff = tuple(
        w * (scale - 2 * q) for w, q in zip(market.weights, point, strict=True)
    )
    charge = tuple(w * scale * market.fee for w in market.weights)
    menu = price_tree(market, arm, coeff, charge)
    candidates = []
    for low, (left, p) in sorted(menu.items()):
        if low > LIMIT:
            continue
        candidates.append((Fraction(left), ((p, 1),)))
        if low == LIMIT:
            continue
        for high, (right, q) in sorted(menu.items()):
            if high > LIMIT:
                n = high - LIMIT
                m = LIMIT - low
                candidates.append(
                    (Fraction(left * n + right * m, n + m), ((p, n), (q, m)))
                )
    score, winner = max(candidates, key=lambda r: r[0])
    check = 0
    for plan, count in winner:
        v, b = market.features(plan, int(arm != "naive"))
        check += count * sum(coeff[z] * v[z] - charge[z] * b[z] for z in STATES)
    if score != Fraction(check, sum(c for _, c in winner)):
        raise ArithmeticError("forward and adjoint differ")
    return score, winner
