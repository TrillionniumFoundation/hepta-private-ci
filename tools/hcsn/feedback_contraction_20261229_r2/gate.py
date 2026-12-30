"""Exact rational sufficient stability margins for interacting readiness cells.

The gate consumes externally justified hazard bounds. It does not infer these
bounds from arbitrary neural code, prove model accuracy, or optimize task loss.
"""
from fractions import Fraction


def rational(value):
    """Interpret supplied rational strings/integers, or exact finite floats."""
    if isinstance(value, bool):
        raise ValueError("Boolean is not a rate or weight")
    try:
        return Fraction(value)
    except (ValueError, TypeError, OverflowError, ZeroDivisionError) as error:
        raise ValueError("finite rational value required") from error


def compile_margin(recovery, lower, upper, influence, weights):
    """Return a sufficient weighted Hamming contraction and count gain.

    influence[i][j] bounds the change of hazard i when readiness j changes.
    Rows are receiving neurons; columns are perturbed readiness coordinates.
    A nonpositive margin is inconclusive. Hazards must ignore their own ready
    bit; the actual firing intensity is readiness[i] * hazard[i].
    """
    rho, lo, hi, w = [tuple(map(rational, x)) for x in
                      (recovery, lower, upper, weights)]
    n = len(rho)
    matrix = tuple(tuple(map(rational, row)) for row in influence)
    if n < 1 or any(len(v) != n for v in (lo, hi, w, matrix)):
        raise ValueError("nonempty dimensions must agree")
    if any(len(row) != n for row in matrix):
        raise ValueError("influence must be square")
    if any(r <= 0 or weight <= 0 for r, weight in zip(rho, w)):
        raise ValueError("strictly positive recovery and weights required")
    if any(not 0 <= low <= high <= 1 for low, high in zip(lo, hi)):
        raise ValueError("hazards must satisfy 0 <= lower <= upper <= 1")
    if any(value < 0 for row in matrix for value in row):
        raise ValueError("influence bounds must be nonnegative")
    if any(matrix[i][i] != 0 for i in range(n)):
        raise ValueError("hazard must not depend on its own readiness bit")
    margins = tuple(rho[j] + lo[j] - sum(w[i]*matrix[i][j]
                    for i in range(n))/w[j] for j in range(n))
    gamma = min(margins)
    count_gain = max((hi[j] + sum(matrix[i][j] for i in range(n)))/w[j]
                     for j in range(n))
    return dict(admitted=gamma > 0, gamma=gamma, coordinate_margins=margins,
                weights=w, count_gain=count_gain,
                scope="sufficient conditional stochastic stability, not task quality")


def table_bounds(table):
    """Exact finite-state oracle; the table costs O(n * 2**n) storage."""
    rows = tuple(tuple(map(rational, row)) for row in table)
    n = len(rows)
    if n < 1 or any(len(row) != 2**n for row in rows):
        raise ValueError("one hazard row per cell and column per binary state")
    if any(not 0 <= value <= 1 for row in rows for value in row):
        raise ValueError("table rates outside [0,1]")
    if any(rows[i][s] != rows[i][s ^ (1 << i)]
           for i in range(n) for s in range(2**n)):
        raise ValueError("table hazards depend on own readiness")
    matrix = tuple(tuple(Fraction(0) if i == j else
                         max(abs(rows[i][s] - rows[i][s ^ (1 << j)])
                             for s in range(2**n))
                         for j in range(n)) for i in range(n))
    return tuple(map(min, rows)), tuple(map(max, rows)), matrix
