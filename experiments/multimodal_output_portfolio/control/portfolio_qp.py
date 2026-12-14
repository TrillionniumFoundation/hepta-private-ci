"""Exact-rational reference for a small, physically divisible portfolio.

Maximize benefit*w - risk_aversion/2 * w' covariance w, subject to
0 <= w <= caps, sum(w) <= 1, and explicit linear resource bounds.
The unallocated share is an idle baseline. This is NOT a compute-time SDE,
discrete decoder scheduler, nonlinear recursive NDU solver, or large-scale QP.
"""

from fractions import Fraction
from itertools import combinations
import math


def rational(value):
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("nonfinite coefficient")
    return Fraction(str(value)) if isinstance(value, float) else Fraction(value)


def linear_solve(matrix, vector):
    """Exact Gauss-Jordan for bounded research matrices; None if singular."""
    n = len(vector)
    rows = [list(row) + [rhs] for row, rhs in zip(matrix, vector, strict=True)]
    for column in range(n):
        pivot = next((i for i in range(column, n) if rows[i][column]), None)
        if pivot is None:
            return None
        rows[column], rows[pivot] = rows[pivot], rows[column]
        scale = rows[column][column]
        rows[column] = [x / scale for x in rows[column]]
        for i in range(n):
            if i != column:
                scale = rows[i][column]
                rows[i] = [x - scale * y for x, y in zip(rows[i], rows[column], strict=True)]
    return tuple(row[-1] for row in rows)


def require_positive_definite(matrix):
    """Symmetric exact LDL pivots, not a diagonal-dominance substitute."""
    n = len(matrix)
    if any(matrix[i][j] != matrix[j][i] for i in range(n) for j in range(n)):
        raise ValueError("covariance must be symmetric")
    lower = [[Fraction(int(i == j)) for j in range(n)] for i in range(n)]
    diagonal = []
    for i in range(n):
        pivot = matrix[i][i] - sum(lower[i][j] ** 2 * diagonal[j] for j in range(i))
        if pivot <= 0:
            raise ValueError("this reference requires strictly positive definite covariance")
        diagonal.append(pivot)
        for k in range(i + 1, n):
            lower[k][i] = (matrix[k][i] - sum(lower[k][j] * lower[i][j] * diagonal[j]
                                             for j in range(i))) / pivot


def solve_portfolio(benefits, covariance, *, risk_aversion, caps, resource_limits=()):
    """Return a global optimum for this bounded LP/strictly concave QP.

    Enumerate active independent constraints. Strict convexity makes a feasible
    KKT point globally optimal. At zero risk enumerate every polytope vertex.
    The guarantees are for exact rational inputs and the declared convex model.
    Covariance PSD with null directions, whole-output constraints, fixed setup
    costs and cardinality bounds require other solvers and are not accepted.
    """
    n = len(benefits)
    if not 1 <= n <= 4 or len(caps) != n or len(covariance) != n:
        raise ValueError("one to four aligned candidates required")
    if any(len(row) != n for row in covariance):
        raise ValueError("covariance shape mismatch")
    mu = tuple(map(rational, benefits))
    cov = tuple(tuple(map(rational, row)) for row in covariance)
    upper = tuple(map(rational, caps))
    gamma = rational(risk_aversion)
    if gamma < 0 or any(c < 0 or c > 1 for c in upper):
        raise ValueError("invalid risk or cap")
    require_positive_definite(cov)
    constraints = []
    for i in range(n):
        row = tuple(Fraction(int(i == j)) for j in range(n))
        constraints.extend(((row, upper[i]), (tuple(-x for x in row), Fraction(0))))
    constraints.append(((Fraction(1),) * n, Fraction(1)))
    if len(resource_limits) > 2:
        raise ValueError("at most two resource constraints in this bounded reference")
    for coefficients, bound in resource_limits:
        if len(coefficients) != n:
            raise ValueError("resource shape mismatch")
        row, bound = tuple(map(rational, coefficients)), rational(bound)
        if bound < 0 or any(c < 0 for c in row):
            raise ValueError("resources must be nonnegative")
        constraints.append((row, bound))
    hessian = [[gamma * x for x in row] for row in cov]
    best = None
    checked = 0
    sizes = range(n + 1) if gamma else (n,)
    for k in sizes:
        for active in combinations(range(len(constraints)), k):
            checked += 1
            rows = [constraints[i][0] for i in active]
            bounds = [constraints[i][1] for i in active]
            if gamma:
                matrix = [hessian[i] + [row[i] for row in rows] for i in range(n)]
                matrix.extend(list(row) + [Fraction(0)] * k for row in rows)
                answer = linear_solve(matrix, list(mu) + bounds)
                if answer is None or any(x < 0 for x in answer[n:]):
                    continue
                weights, multipliers = answer[:n], answer[n:]
            else:
                answer = linear_solve(rows, bounds)
                if answer is None:
                    continue
                weights, multipliers = answer, ()
            if any(sum(a * w for a, w in zip(row, weights, strict=True)) > bound
                   for row, bound in constraints):
                continue
            value = sum(a * w for a, w in zip(mu, weights, strict=True)) - gamma / 2 * sum(
                weights[i] * cov[i][j] * weights[j] for i in range(n) for j in range(n))
            result = {"weights": weights, "idle": 1 - sum(weights), "value": value,
                      "active_constraints": active, "multipliers": multipliers}
            if gamma:
                return {**result, "active_sets_checked": checked,
                        "certificate": "exact_feasible_KKT_strictly_concave_QP"}
            if best is None or value > best["value"] or (value == best["value"] and weights < best["weights"]):
                best = result
    if best is None:
        raise ArithmeticError("no certified optimum found")
    return {**best, "active_sets_checked": checked,
            "certificate": "complete_exact_vertex_enumeration_bounded_LP"}
