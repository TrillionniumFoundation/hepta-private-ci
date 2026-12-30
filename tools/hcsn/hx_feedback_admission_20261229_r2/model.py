"""Actual fixed HX F with an exact-rational recurrent weight admission gate."""
from fractions import Fraction
import math

import numpy as np
from scipy.special import expit, ndtr

BASE = (.08, .02, .23, .6, .27, .01, 1., 6.39, 61.68)
RECOVERY = Fraction(1, 2)
LIPSCHITZ = Fraction(2189, 1600)
TARGET_MARGIN = Fraction(1, 10)


def _fraction(value):
    if isinstance(value, Fraction):
        return value
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("finite real matrix entries required")
    return Fraction(number)


def _matrix(weights):
    rows = tuple(tuple(_fraction(value) for value in row) for row in weights)
    if not 1 <= len(rows) <= 128 or any(len(row) != len(rows) for row in rows):
        raise ValueError("square matrix of size 1 through 128 required")
    return rows


def first_hit(distance):
    """F and dF/dx for the fixed financial tuple; x is log distance."""
    x = np.asarray(distance, dtype=float)
    if not np.isfinite(x).all() or np.any(x < .005) or np.any(x > 1):
        raise ValueError("distance outside the declared [.005, 1] profile")
    r, delta, sigma, _, _, _, maturity, _, _ = BASE
    a = (r-delta-sigma*sigma/2)/(sigma*sigma)
    s = sigma*math.sqrt(maturity)
    u, v = -x/s-a*s, -x/s+a*s
    discounted_cdf = np.exp(-2*a*x)*ndtr(v)
    value = ndtr(u)+discounted_cdf
    derivative = -2*np.exp(-u*u/2)/(s*math.sqrt(2*math.pi))-2*a*discounted_cdf
    if not np.isfinite(value).all() or not np.isfinite(derivative).all():
        raise ArithmeticError("nonfinite fixed-HX result")
    return value, derivative


def hazards(weights, bias, memory):
    """Neural hazards and analytic state/bias/weight derivatives.

    Weight derivative row i has support only in output i. Matrix admission
    is a separate explicit operation, so unsafe matrices remain diagnosable.
    """
    exact = _matrix(weights)
    w = np.array(exact, dtype=float)
    b, y = np.asarray(bias, dtype=float), np.asarray(memory, dtype=float)
    n = len(exact)
    if b.shape != (n,) or y.shape != (n,) or not np.isfinite(b).all() or not np.isfinite(y).all():
        raise ValueError("finite bias and memory vectors of the matrix size required")
    if np.any(y < 0) or np.any(y > 1):
        raise ValueError("memory must lie in [0, 1]")
    with np.errstate(over="ignore", invalid="ignore"):
        pre = b+w@y
    if not np.isfinite(pre).all():
        raise ValueError("nonfinite preactivation outside the numerical profile")
    sigmoid = expit(pre)
    distance = .005+.995*sigmoid
    value, derivative = first_hit(distance)
    chain = derivative*.995*sigmoid*(1-sigmoid)
    return {"hazard": value, "distance": distance, "memory_jacobian": chain[:, None]*w,
            "bias_jacobian_diagonal": chain, "weight_jacobian_rows": chain[:, None]*y}


def admission(weights, target_margin=TARGET_MARGIN):
    """The margin is for the readiness comparison block, not full memory."""
    exact = _matrix(weights)
    target = _fraction(target_margin)
    if not 0 < target < RECOVERY:
        raise ValueError("target margin must lie strictly between zero and 1/2")
    n = len(exact)
    sums = tuple(sum(abs(exact[i][j]) for i in range(n)) for j in range(n))
    margins = tuple(RECOVERY-LIPSCHITZ*x for x in sums)
    return {"admitted": min(margins) >= target,
            "column_l1": sums, "comparison_margins": margins,
            "target_margin": target, "column_budget": (RECOVERY-target)/LIPSCHITZ,
            "lipschitz_matrix": tuple(tuple(LIPSCHITZ*abs(x) for x in row) for row in exact)}


def _inward_float(value):
    result = float(value)
    if abs(Fraction(result)) > abs(value):
        result = math.nextafter(result, 0.)
    return result


def radial_admission(weights, target_margin=TARGET_MARGIN):
    """Scale whole columns inward, then round each entry toward zero if needed.

    This is radial scaling in each column, not an orthogonal projection.
    Returned F64 entries themselves pass the exact rational gate.
    """
    exact = _matrix(weights)
    check = admission(exact, target_margin)
    budget = check["column_budget"]
    scale = tuple(min(Fraction(1), budget/x) if x else Fraction(1)
                  for x in check["column_l1"])
    value = np.array([[_inward_float(x*scale[j]) for j, x in enumerate(row)] for row in exact])
    after = admission(value, target_margin)
    if not after["admitted"]:
        raise ArithmeticError("inward rounding failed exact admission")
    return {"weights": value, "column_scales": scale, "before": check, "after": after}


def edit_bound(old_weights, old_bias, new_weights, new_bias):
    """Uniform hazard difference on the full memory box, with fixed HX tuple."""
    old, new = _matrix(old_weights), _matrix(new_weights)
    b0, b1 = tuple(map(_fraction, old_bias)), tuple(map(_fraction, new_bias))
    n = len(old)
    if len(new) != n or len(b0) != n or len(b1) != n:
        raise ValueError("edit dimensions differ")
    return tuple(min(Fraction(1), LIPSCHITZ*(abs(b1[i]-b0[i])+
                       sum(abs(new[i][j]-old[i][j]) for j in range(n)))) for i in range(n))
