"""Exact rational sufficient Wasserstein margins for finite-memory PDMPs.

Inputs are externally justified hazard bounds, not automatically inferred
from neural code. Diagonal influence is allowed: own memory is a state.
"""

from fractions import Fraction


def rational(value):
    if isinstance(value, bool):
        raise ValueError("Boolean is not a model constant")
    try:
        return Fraction(value)
    except (TypeError, ValueError, ZeroDivisionError, OverflowError) as error:
        raise ValueError("Finite rational input required") from error


def unit_bank(rates, weights):
    """Explicit exact unit-sum normalization; return original total as well."""
    lam, w = tuple(map(rational, rates)), tuple(map(rational, weights))
    if not lam or len(lam) != len(w) or min(lam) <= 0 or min(w) <= 0:
        raise ValueError("Nonempty positive equally sized rates and weights required")
    total = sum(w)
    return lam, tuple(value/total for value in w), total


def gain(rates, weights, gamma, mode):
    """The two physical drift conventions have different feedback gains."""
    if mode not in ("lowpass", "raw"):
        raise ValueError("mode must be lowpass or raw")
    lam, w = tuple(map(rational, rates)), tuple(map(rational, weights))
    g = rational(gamma)
    if not lam or len(lam) != len(w) or min(w) <= 0 or sum(w) != 1:
        raise ValueError("Positive unit-sum bank required")
    if not 0 <= g < min(lam):
        raise ValueError("gamma must lie in [0,min(rate))")
    drive = lam if mode == "lowpass" else (Fraction(1),)*len(lam)
    return sum(wk*bk/(lk-g) for wk, bk, lk in zip(w, drive, lam))


def compile_margin(recovery, lower, influence, rates, weights,
                   ready_weights, gamma, mode="lowpass"):
    """Return a strict sufficient margin and positive full-state metric.

    gamma=0 checks static admission; positive gamma supplies the stated
    quantitative exponential rate. Rejection does not prove instability.
    """
    rho, lo, alpha = [tuple(map(rational, values))
                       for values in (recovery, lower, ready_weights)]
    matrix = tuple(tuple(map(rational, row)) for row in influence)
    n = len(rho)
    if n < 1 or any(len(values) != n for values in (lo, alpha, matrix)):
        raise ValueError("Cell dimensions must agree")
    if any(len(row) != n for row in matrix):
        raise ValueError("Influence matrix must be square")
    if min(rho) <= 0 or min(alpha) <= 0 or min(lo) < 0:
        raise ValueError("Positive recovery/metric and nonnegative lower rate required")
    if any(value < 0 for row in matrix for value in row):
        raise ValueError("Influence bounds must be nonnegative")
    lam, w = tuple(map(rational, rates)), tuple(map(rational, weights))
    g = rational(gamma)
    transfer = gain(lam, w, g, mode)
    diagonal = tuple(r+l for r, l in zip(rho, lo))
    columns = tuple(sum(alpha[i]*matrix[i][j] for i in range(n))
                    for j in range(n))
    slack = tuple((diagonal[j]-g)*alpha[j]-transfer*columns[j]
                  for j in range(n))
    admitted = min(slack) > 0
    beta = None
    if admitted:
        extra = tuple(value/(2*transfer) for value in slack)
        beta = tuple(tuple(w[k]*(columns[j]+extra[j])/(lam[k]-g)
                           for k in range(len(lam))) for j in range(n))
    return dict(admitted=admitted, gamma=g, gain=transfer, D=diagonal,
                influence=matrix, rates=lam, weights=w, alpha=alpha,
                columns=columns, slack=slack, beta=beta, mode=mode,
                scope="Sufficient full-state PDMP bound, not task quality")
