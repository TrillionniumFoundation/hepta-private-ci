"""Bounded exact repair of small serialized F32 linear circuits.

This is an exhaustive finite-neighborhood synthesizer, not a full network solver.
It checks exact dyadic equalities and an exact squared-norm budget. Real-linear
equalities do not imply equal floating-point execution in an arbitrary kernel.
"""

from fractions import Fraction
from itertools import product
import math

import numpy as np
import sympy as sp


def f(value):
    return Fraction.from_float(float(value))


def synthesize(initial, rows, rhs, mutable, radius=2, budget_squared=None, max_candidates=100000):
    initial = np.asarray(initial)
    if initial.dtype != np.float32 or initial.ndim != 1 or not 1 <= initial.size <= 64:
        raise ValueError("initial must be a one-dimensional F32 vector of length 1..64")
    a = np.asarray(rows, dtype=np.float64)
    b = np.asarray(rhs, dtype=np.float64)
    if a.ndim != 2 or a.shape[1] != initial.size or not 1 <= a.shape[0] <= 64 or b.shape != (a.shape[0],):
        raise ValueError("invalid linear constraints")
    if not all(np.all(np.isfinite(x)) for x in (initial, a, b)):
        raise ValueError("nonfinite input")
    if type(radius) is not int or not 0 <= radius <= 4:
        raise ValueError("radius must be an integer in 0..4")
    if type(max_candidates) is not int or not 1 <= max_candidates <= 100000:
        raise ValueError("max_candidates must be an integer in 1..100000")
    indices = tuple(mutable)
    if not 0 <= len(indices) <= 8 or len(set(indices)) != len(indices) or any(type(i) is not int or not 0 <= i < len(initial) for i in indices):
        raise ValueError("mutable indices must be unique and in bounds; at most eight")
    if budget_squared is not None and (not isinstance(budget_squared, Fraction) or budget_squared < 0):
        raise ValueError("budget_squared must be a nonnegative Fraction")
    constraints = [[f(v) for v in row] for row in a]
    target = [f(v) for v in b]
    ma = sp.Matrix([[sp.Rational(v.numerator, v.denominator) for v in row] for row in constraints])
    mb = sp.Matrix([sp.Rational(v.numerator, v.denominator) for v in target])
    feasible_real = ma.rank() == ma.row_join(mb).rank()
    result = {"real_equalities_feasible": bool(feasible_real), "enumerated": 0, "exact_equalities_pass": 0, "exact_budget_pass": 0}
    if not feasible_real:
        return result | {"status": "infeasible_real_linear_equalities", "candidate": None}
    neighborhoods = []
    for index in indices:
        values = {int(initial[index].view(np.uint32)): initial[index]}
        for direction in (-np.inf, np.inf):
            v = initial[index]
            for _ in range(radius):
                v = np.nextafter(v, np.float32(direction), dtype=np.float32)
                if np.isfinite(v):
                    values[int(v.view(np.uint32))] = v
        neighborhoods.append(tuple(values[k] for k in sorted(values)))
    count = math.prod(len(values) for values in neighborhoods)
    if count > max_candidates:
        raise ValueError("declared finite candidate limit exceeded")
    best = None
    for replacement in product(*neighborhoods):
        candidate = initial.copy()
        candidate[list(indices)] = replacement
        q = [f(v) for v in candidate]
        result["enumerated"] += 1
        if any(sum(c * v for c, v in zip(row, q)) != t for row, t in zip(constraints, target)):
            continue
        result["exact_equalities_pass"] += 1
        squared = sum(v * v for v in q)
        if budget_squared is not None and squared > budget_squared:
            continue
        result["exact_budget_pass"] += 1
        distance = sum((v - f(old)) ** 2 for v, old in zip(q, initial))
        words = tuple(int(v) for v in candidate.view(np.uint32))
        order = (squared, distance, words)
        if best is None or order < best[0]:
            best = (order, candidate)
    if best is None:
        return result | {"status": "not_found_in_declared_neighborhood", "candidate": None}
    return result | {
        "status": "found",
        "candidate": best[1],
        "squared_norm": str(best[0][0]),
        "squared_distance_from_initial": str(best[0][1]),
        "optimality_scope": "Exact minimum squared norm among all enumerated admissible F32 candidates; not a global lattice optimum",
    }
