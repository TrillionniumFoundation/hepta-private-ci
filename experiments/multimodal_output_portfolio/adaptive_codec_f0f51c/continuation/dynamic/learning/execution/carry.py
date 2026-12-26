"""Per-root exact integer pacing, including a sharp rolling-window result for the three-ticket case."""

import itertools
import json
import math
from dataclasses import dataclass
from fractions import Fraction as R
from pathlib import Path

import empirical as emp
import optimum as op
import reservation as pr
import select_portfolio as sel

import schedule6

HERE = Path(__file__).resolve().parent
D = op.TICK
BASE = 65
SLOT = 17
CASH = 8
SECOND = (0, 0, 1, 0, 1, 0, 1, 0, 1, 0, 0, 0, 2, 0, 0, 0, 2)
THIRD = (0, 0, 1, 0, 1, 0, 0, 0, 2, 0, 0, 0, 2, 0, 0, 0, 2)
POTENTIAL = (
    4,
    0,
    13,
    9,
    22,
    18,
    14,
    10,
    6,
    2,
    15,
    11,
    24,
    20,
    16,
    12,
    8,
    4,
    17,
    13,
    26,
    22,
    18,
    14,
    10,
    6,
    19,
    15,
    28,
    24,
)


@dataclass(frozen=True)
class Payment:
    first: int
    second: int
    address: tuple

    @classmethod
    def parse(cls, items):
        position = [-1] * 3
        units = [0] * 3
        for i, (plan, n) in enumerate(items):
            if plan[0] != "E" or type(n) is not int or n <= 0:
                raise ValueError("initial entitlement")
            depth, rem = divmod(pr.valid("joint", plan) - BASE, SLOT)
            if rem or not 0 <= depth <= 2 or position[depth] != -1:
                raise ValueError("one plan per cost")
            position[depth] = i
            units[depth] = n
        p, g = sum(units[1:]), units[2]
        if sum(units) != D or units[0] == 0 or not p or SLOT * (p + g) > CASH * D:
            raise ValueError("budget")
        return cls(p, g, tuple(position))

    def step(self, phase):
        r, s = phase
        p, g = self.first, self.second
        if not 0 <= r < D or not 0 <= s < p:
            raise ValueError("residue")
        pay, r = divmod(r + p, D)
        extra, s = divmod(s + pay * g, p)
        idx = self.address[pay + extra]
        if idx < 0:
            raise ArithmeticError("missing ticket")
        return (r, s), idx

    def totals(self, n, phase):
        r, s = phase
        p, g = self.first, self.second
        if not 0 <= r < D or not 0 <= s < p or n < 0:
            raise ValueError("residue")
        k, r = divmod(n * p + r, D)
        l, s = divmod(k * g + s, p)
        return (r, s), (n - k, k - l, l)

    def capacity(self):
        p, g = self.first, self.second
        if g == p:
            bound = 32
        elif not g:
            bound = 16
        else:
            bound = math.ceil(17 * (2 + R(g, p))) - 1
        for n in range(1, 10001):
            _, (_, one, two) = self.totals(n, (D - 1, p - 1))
            if SLOT * (one + 2 * two) - CASH * n == bound:
                return bound, n
        raise ArithmeticError("no sharp window witness")


def clip_proof():
    edges = 0
    for s, k in itertools.product(range(30), range(3)):
        raw = s + CASH - SLOT * k
        if raw < 0:
            continue
        target = min(raw, 29)
        spill = raw - target
        if SLOT * int(k == 2) - 2 - 4 * spill > POTENTIAL[s] - POTENTIAL[target]:
            raise ArithmeticError("potential inequality")
        edges += 1
    return edges


@dataclass(frozen=True)
class Cycle:
    # Mix cycles with two and three double attempts; thin single attempts only.
    alpha: int
    skip: int
    total: int

    @classmethod
    def parameters(cls, payment):
        p, g = payment.first, payment.second
        alpha = 17 * g - 2 * D
        total = 8 * D - 34 * g
        skip = 8 * D - 17 * (p + g)
        if not 0 < alpha < D or not 0 <= skip < total:
            raise ValueError("different mixture")
        return cls(alpha, skip, total)

    def step(self, state):
        pos, kind, rem = state
        if not 0 <= pos < 17 or not 0 <= kind < D or not 0 <= rem < self.total:
            raise ValueError("invalid cycle position")
        depth = (THIRD if kind + self.alpha >= D else SECOND)[pos]
        if depth == 1:
            omitted, rem = divmod(rem + self.skip, self.total)
            depth -= omitted
        pos = (pos + 1) % 17
        if pos == 0:
            kind = (kind + self.alpha) % D
        return (pos, kind, rem), depth

    def check(self, payment):
        words = []
        for k, seq in enumerate((SECOND, THIRD), 2):
            cash = list(itertools.accumulate((8 - 17 * d for d in seq), initial=0))
            if cash[-1] or min(cash) < 0 or max(cash) > 30 or seq.count(2) != k:
                raise ArithmeticError("bad word")
            words.append(cash)
        double = (2 + R(self.alpha, D)) / 17
        single = (R(8, 17) - 2 * double) * (1 - R(self.skip, self.total))
        if double != R(payment.second, D) or single + double != R(payment.first, D):
            raise ArithmeticError("marginals")
        # A width-29 process would satisfy this inequality, with no independence assumption.
        violation = 17 * double - 2 - 4 * R(self.skip, D)
        if violation <= 0:
            raise ArithmeticError("non-strict lower bound")
        return {
            "balances": words,
            "edges": clip_proof(),
            "slack": str(violation),
            "finite_contradiction": int(
                (4 * 29 + max(POTENTIAL) - min(POTENTIAL)) / violation
            )
            + 1,
            "alpha": self.alpha,
            "skip": self.skip,
            "denominator": self.total,
            "single": str(single),
            "double": str(double),
            "tight": 30,
        }


def proof():
    grouped = {}
    for key, spec in sel.verified()["models"].items():
        for i, items in enumerate(schedule6.rows(spec)):
            payment = Payment.parse(items)
            grouped.setdefault(payment, []).append(f"{key}-{i}")
    out = []
    for payment, roots in grouped.items():
        p, g = payment.first, payment.second
        cap, n = payment.capacity()
        record = {
            "first": p,
            "second": g,
            "address": payment.address,
            "roots": roots,
            "general_buffer": cap,
            "earliest": n,
        }
        if g in (0, p):
            # For the support {0,k}, a window must admit ceil(n * P/D) purchases.
            floor_required = 17 * (1 + int(g == p)) * math.ceil(R(n * p, D)) - 8 * n
            if floor_required != cap:
                raise ArithmeticError("count necessity")
            record["tight"] = cap
        else:
            record["cycle"] = Cycle.parameters(payment).check(payment)
        for phase in ((0, 0), (D - 1, p - 1), (123456, 789)):
            counts = [0] * 3
            r = phase
            for j in range(1, 3001):
                r, idx = payment.step(r)
                counts[payment.address.index(idx)] += 1
                if payment.totals(j, phase) != (r, tuple(counts)):
                    raise ArithmeticError("direct count vs streaming")
                excess = 17 * (counts[1] + 2 * counts[2]) - 8 * j
                if excess > (cap if phase != (0, 0) else 0):
                    raise ArithmeticError("prefix")
        out.append(record)
    return {
        "versions": {
            p.name: emp.digest(p)
            for p in (
                Path(__file__),
                sel.LOCK,
                HERE / "PLAN_ZH.md",
                Path(schedule6.__file__),
            )
        },
        "classes": out,
    }


if __name__ == "__main__":
    data = proof()
    print(
        [
            (
                len(v["roots"]),
                v["general_buffer"],
                v["earliest"],
                v.get("tight", v.get("cycle")),
            )
            for v in data["classes"]
        ]
    )
    file = HERE / "carry_v1.json"
    if file.exists():
        if json.loads(file.read_text()) != json.loads(json.dumps(data)):
            raise ValueError("changed funding")
    else:
        with file.open("x") as f:
            print(json.dumps(data, sort_keys=True, indent=2), file=f)
