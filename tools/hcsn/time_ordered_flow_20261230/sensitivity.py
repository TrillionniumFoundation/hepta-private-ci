"""Fixed-grid directional sensitivity of an externally specified Markov flow.

Exact endpoint matrices and vectors use immutable tuples of Fractions. Q is
conservative with nonnegative off-diagonals; its direction R is conservative
and may be signed. N and T are fixed, with no differentiation of grid choice.
The returned rational budget bounds time-freezing error in exact arithmetic.
It excludes all expm_frechet, matrix-product and input-conversion rounding.
"""
from dataclasses import dataclass
from fractions import Fraction as F

import numpy as np
from scipy.linalg import expm_frechet

from .flow import _difference, _norm

MAX_DIM, MAX_STEPS, MAX_BITS = 16, 128, 128
MAX_SCALED_NORM = F(32)


def _exact(value):
    if (type(value) is not F or abs(value.numerator).bit_length() > MAX_BITS
            or value.denominator.bit_length() > MAX_BITS):
        raise ValueError("exact Fraction within the 128-bit input profile required")
    return value


def _matrix(values, size, markov):
    if type(values) is not tuple or len(values) != size:
        raise ValueError("immutable square matrices of equal dimension required")
    for i, row in enumerate(values):
        if type(row) is not tuple or len(row) != size:
            raise ValueError("immutable square row required")
        for value in row:
            _exact(value)
        if sum(row, F()) != 0:
            raise ValueError("matrix rows must sum exactly to zero; no diagonal repair")
        if markov and any(x < 0 for j, x in enumerate(row) if i != j):
            raise ValueError("Q off-diagonal rates must be nonnegative")


@dataclass(frozen=True)
class Direction:
    left: tuple
    right: tuple
    dleft: tuple
    dright: tuple
    duration: F
    steps: int


def prepare(left, right, dleft, dright, duration, steps):
    """No implicit normalization, diagonal repair or floating conversion."""
    if type(left) is not tuple or not 2 <= len(left) <= MAX_DIM:
        raise ValueError("dimension must be in [2, 16]")
    if type(steps) is not int or not 1 <= steps <= MAX_STEPS or _exact(duration) <= 0:
        raise ValueError("positive exact T and fixed integer N in [1, 128] required")
    for matrix, markov in ((left, True), (right, True), (dleft, False), (dright, False)):
        _matrix(matrix, len(left), markov)
        if duration*_norm(matrix)/steps > MAX_SCALED_NORM:
            raise ValueError("per-step scaled endpoint norm exceeds 32")
    return Direction(left, right, dleft, dright, duration, steps)


def _vectors(direction, prior, tangent):
    if type(direction) is not Direction:
        raise ValueError("Direction required")
    prepare(direction.left, direction.right, direction.dleft, direction.dright,
            direction.duration, direction.steps)
    for vector in (prior, tangent):
        if type(vector) is not tuple or len(vector) != len(direction.left):
            raise ValueError("exact immutable vectors matching the matrix dimension required")
        for value in vector:
            _exact(value)
    if min(prior) < 0 or sum(prior, F()) != 1 or sum(tangent, F()) != 0:
        raise ValueError("prior must be a probability and tangent must sum exactly to zero")


def budget(direction, prior, tangent):
    """Exact freezing bound; radius concerns Q+theta R and p0+theta S0."""
    _vectors(direction, prior, tangent)
    t, n = direction.duration, direction.steps
    eq = _norm(_difference(direction.right, direction.left))*t/(4*n)
    er = _norm(_difference(direction.dright, direction.dleft))*t/(4*n)
    integral = t*(_norm(direction.dleft)+_norm(direction.dright))/2
    norm_s0 = sum((abs(x) for x in tangent), F())
    radii = [p/abs(s) for p, s in zip(prior, tangent) if s]
    for q, r in ((direction.left, direction.dleft), (direction.right, direction.dright)):
        radii.extend(q[i][j]/abs(r[i][j]) for i in range(len(q))
                     for j in range(len(q)) if i != j and r[i][j])
    radius = min(radii) if radii else None
    return {"epsilon_Q": eq, "epsilon_R": er, "R_integral_upper": integral,
            "initial_tangent_l1": norm_s0, "state_l1_bound": eq,
            "tangent_l1_bound": eq*(norm_s0+integral)+er,
            "symmetric_parameter_radius": radius,
            "direction_status": "ambient/formal; feasibility not certified" if radius == 0
                                else "locally two-sided feasible (unbounded if radius is null)",
            "scope": "exact-arithmetic time-freezing error; floating evaluation errors excluded"}


def evaluate(direction, prior, tangent):
    """Binary64 diagnostic of the fixed-N product derivative; no autograd claim."""
    error_budget = budget(direction, prior, tangent)
    p, s = np.array(prior, dtype=float), np.array(tangent, dtype=float)
    h = direction.duration/direction.steps
    for k in range(direction.steps):
        weight = F(2*k+1, 2*direction.steps)
        q = [[float(h*((1-weight)*a+weight*b)) for a, b in zip(ar, br)]
             for ar, br in zip(direction.left, direction.right)]
        r = [[float(h*((1-weight)*a+weight*b)) for a, b in zip(ar, br)]
             for ar, br in zip(direction.dleft, direction.dright)]
        exponential, derivative = expm_frechet(q, r, compute_expm=True)
        old_p = p
        p = old_p @ exponential
        s = s @ exponential+old_p @ derivative
    if not np.isfinite(p).all() or not np.isfinite(s).all():
        raise ArithmeticError("nonfinite floating sensitivity diagnostic")
    return {"state": p, "tangent": s, "budget": error_budget,
            "frechet_calls": direction.steps,
            "state_mass_residual": float(p.sum()-1), "tangent_mass_residual": float(s.sum())}
