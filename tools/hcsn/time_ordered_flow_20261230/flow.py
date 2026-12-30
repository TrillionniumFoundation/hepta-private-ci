"""Tolerance-controlled affine-in-time Markov flow for HCSN distributions.

Rows are distributions. Off-diagonal binary64 rates define exact rational
generators; diagonals are reconstructed. The midpoint bound concerns exact
arithmetic; enclose() additionally includes directed uniformization errors.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import math

import numpy as np
from scipy.linalg import expm


def generator(rates):
    array = np.asarray(rates)
    if np.iscomplexobj(array) or array.dtype.kind == "b":
        raise ValueError("real rates required")
    array = np.asarray(array, dtype=np.float64)
    if array.ndim != 2 or array.shape[0] != array.shape[1] or not 2 <= len(array) <= 64:
        raise ValueError("square rate array of dimension 2 through 64 required")
    if not np.isfinite(array).all():
        raise ValueError("finite rates required")
    q = [[F(float(v)) for v in row] for row in array]
    for i, row in enumerate(q):
        if any(v < 0 for j, v in enumerate(row) if i != j):
            raise ValueError("off-diagonal rates must be nonnegative")
        if row[i] > 0:
            raise ValueError("supply zero or a nonpositive diagonal")
        exact_diagonal = -sum((v for j, v in enumerate(row) if i != j), F())
        allowance = F(32*np.finfo(np.float64).eps)*max(F(1), -exact_diagonal)
        if row[i] != 0 and abs(row[i]-exact_diagonal) > allowance:
            raise ValueError("nonconservative supplied diagonal; tilted generators require a different bound")
        row[i] = exact_diagonal
    return tuple(tuple(row) for row in q)


def _product(a, b):
    n = len(a)
    return [[sum((a[i][k]*b[k][j] for k in range(n)), F())
             for j in range(n)] for i in range(n)]


def _difference(a, b):
    return [[x-y for x, y in zip(ar, br)] for ar, br in zip(a, b)]


def _norm(a):
    return max(sum((abs(v) for v in row), F()) for row in a)


def _positive(value, name):
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(name + " must be a finite positive real")
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise ValueError(name + " must be a finite positive real")
    return F(value)


def outward(value):
    if value == 0:
        return 0.0
    return math.nextafter(float(value), math.inf)


@dataclass(frozen=True)
class Plan:
    left: tuple
    right: tuple
    duration: F
    tolerance: F
    steps: int
    delta_norm: F
    commutator_norm: F
    delta_squared_norm: F
    bound: F

    def midpoint(self, index):
        if type(index) is not int or not 0 <= index < self.steps:
            raise ValueError("midpoint index outside plan")
        weight = F(2*index+1, 2*self.steps)
        return [[(1-weight)*x+weight*y for x, y in zip(a, b)]
                for a, b in zip(self.left, self.right)]

    def summary(self):
        return {"steps": self.steps, "duration": float(self.duration),
                "tolerance": float(self.tolerance),
                "freezing_l1_bound_upper": outward(self.bound),
                "delta_norm_upper": outward(self.delta_norm),
                "commutator_norm_upper": outward(self.commutator_norm),
                "delta_squared_norm_upper": outward(self.delta_squared_norm),
                "diagonal_contract": "exact negative sum of stored off-diagonal rates",
                "scope": "conservative row generators; affine rates in physical time"}


def plan(left, right, duration, tolerance, *, max_steps=8192, fixed_steps=None):
    a, b = generator(left), generator(right)
    if len(a) != len(b):
        raise ValueError("endpoint dimensions must agree")
    horizon = _positive(duration, "duration")
    tolerance = _positive(tolerance, "tolerance")
    if type(max_steps) is not int or max_steps < 1:
        raise ValueError("max_steps must be a positive integer")
    delta = _difference(b, a)
    slope = _norm(delta)
    comm = _norm(_difference(_product(a, delta), _product(delta, a)))
    square = _norm(_product(delta, delta))

    def bound(n):
        if comm == 0:
            return F()
        return min(F(2), slope*horizon/(4*n),
                   comm*horizon*horizon/(12*n*n)
                   + square*horizon*horizon/(64*n*n*n))

    if fixed_steps is not None:
        if type(fixed_steps) is not int or not 1 <= fixed_steps <= max_steps:
            raise ValueError("fixed_steps outside resource limit")
        steps = fixed_steps
    else:
        low, high = 1, 1
        while bound(high) > tolerance and high < max_steps:
            high = min(2*high, max_steps)
        if bound(high) > tolerance:
            raise ValueError("tolerance requires more than max_steps; no silent relaxation")
        while low < high:
            middle = (low+high)//2
            if bound(middle) <= tolerance:
                high = middle
            else:
                low = middle+1
        steps = low
    return Plan(a, b, horizon, tolerance, steps, slope, comm, square, bound(steps))


def _prior(prior, size):
    values = [F(float(x)) for x in prior]
    if len(values) != size or min(values) < 0 or sum(values, F()) != 1:
        raise ValueError("prior must be an exactly normalized binary64 row distribution")
    return values


def propagate(schedule, prior):
    """Binary64 candidate; bound excludes expm and matrix-rounding errors."""
    p = np.asarray(prior, dtype=np.float64).copy()
    if (p.shape != (len(schedule.left),) or not np.isfinite(p).all()
            or p.min() < -1e-12 or abs(float(p.sum())-1) > 1e-10):
        raise ValueError("finite normalized floating row distribution required")
    h = float(schedule.duration/schedule.steps)
    for index in range(schedule.steps):
        q = np.array([[float(x) for x in row] for row in schedule.midpoint(index)])
        p = p @ expm(h*q)
    if not np.isfinite(p).all():
        raise ArithmeticError("nonfinite matrix-exponential result")
    return p


def _exp_bounds(x, terms):
    term, total = F(1), F(1)
    for k in range(1, terms+1):
        term *= x/k
        total += term
    if terms+2 <= x:
        raise ValueError("insufficient exponential terms")
    return total, total + term*x/(terms+1)/(1-x/(terms+2))


def _ceil(x):
    return -((-x).__floor__())


def enclose(schedule, prior, *, bits=52, max_terms=256):
    """Rigorous coordinate enclosures for the continuously varying finite model.

    Extends the repository's rational uniformization method to full laws and
    multiple intervals. No BLAS, expm or floating exp enters these bounds.
    """
    if type(bits) is not int or not 16 <= bits <= 80:
        raise ValueError("bits must be an integer in [16, 80]")
    if type(max_terms) is not int or not 32 <= max_terms <= 2048:
        raise ValueError("max_terms must be an integer in [32, 2048]")
    size, denom = len(schedule.left), 1 << bits
    initial = _prior(prior, size)
    lower = [(p*denom).__floor__() for p in initial]
    upper = [_ceil(p*denom) for p in initial]
    h = schedule.duration/schedule.steps
    perturbation, maximum_tail, total_terms = F(), F(), 0
    for index in range(schedule.steps):
        q = schedule.midpoint(index)
        maximum = max(-q[i][i] for i in range(size))
        rate = 1
        while rate < maximum:
            rate *= 2
        counts = []
        for i in range(size):
            row = [(q[i][j]*denom/rate).__floor__() if i != j else 0
                   for j in range(size)]
            row[i] = denom-sum(row)
            if min(row) < 0:
                raise ArithmeticError("uniformization lost positivity")
            counts.append(row)
        defect = max(sum((abs(F(rate*counts[i][j], denom)
                        - F(rate if i == j else 0) - q[i][j])
                        for j in range(size)), F()) for i in range(size))
        perturbation += h*defect
        x = rate*h
        terms = max(32, _ceil(2*x)+32)
        if terms > max_terms:
            raise ValueError("uniformization exceeds max_terms; refine the plan")
        elo, ehi = _exp_bounds(x, terms)
        weight, partial = F(1), F()
        accum_lo, accum_hi = [F() for _ in range(size)], [F() for _ in range(size)]
        for k in range(terms+1):
            if k:
                lower = [sum(lower[i]*counts[i][j] for i in range(size))//denom
                         for j in range(size)]
                upper = [min(denom, _ceil(F(sum(upper[i]*counts[i][j]
                            for i in range(size)), denom))) for j in range(size)]
                weight *= x/k
            partial += weight
            for j in range(size):
                accum_lo[j] += weight*F(lower[j], denom)
                accum_hi[j] += weight*F(upper[j], denom)
        tail = 1-partial/ehi
        maximum_tail = max(maximum_tail, tail)
        lower = [max(0, (v/ehi*denom).__floor__()) for v in accum_lo]
        upper = [min(denom, _ceil((v/elo+tail)*denom)) for v in accum_hi]
        total_terms += terms+1
    # Both exact laws conserve mass; one coordinate costs at most half L1.
    error = (schedule.bound+perturbation)/2
    lows = [max(F(), F(v, denom)-error) for v in lower]
    highs = [min(F(1), F(v, denom)+error) for v in upper]
    displayed_low = [max(0., math.nextafter(float(v), -math.inf)) for v in lows]
    displayed_high = [min(1., math.nextafter(float(v), math.inf)) for v in highs]
    return {"lower": displayed_low, "upper": displayed_high,
            "exact_lower": lows, "exact_upper": highs,
            "uniformization_l1_bound_upper": outward(perturbation),
            "maximum_poisson_tail_upper": outward(maximum_tail),
            "total_poisson_terms": total_terms, "integer_bits": bits,
            "freezing_l1_bound_upper": outward(schedule.bound),
            "maximum_coordinate_width": outward(max(b-a for a, b in zip(lows, highs)))}
