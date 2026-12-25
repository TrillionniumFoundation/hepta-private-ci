"""Exact finite-key admissibility for a frozen linear Hepta readout.

Research oracle only. Rows contain keys, not activations from a live model.
No caller identity, data provenance, deployment or generalization is established.
"""

from dataclasses import dataclass
from fractions import Fraction as Q


@dataclass(frozen=True)
class AdmissibleEdit:
    delta: tuple[tuple[Q, ...], ...]  # output x feature
    guard_rank: int
    joint_rank: int
    free_dimensions_per_output: int
    squared_norm: Q


@dataclass(frozen=True)
class IncompatibleEdit:
    coefficients: tuple[Q, ...]  # guard rows followed by edit rows
    target_contradiction: tuple[Q, ...]


def _scalar(x):
    if isinstance(x, bool) or not isinstance(x, (int, Q, str)):
        raise TypeError("Use exact integers, Fractions or rational strings")
    return Q(x)


def _matrix(rows, width):
    result = [list(map(_scalar, row)) for row in rows]
    if any(len(row) != width for row in result):
        raise ValueError("Ragged or mismatched matrix")
    return result


def _rref(a, b):
    """Reduce A X = B and retain exact left row transformations."""
    a, b = [row[:] for row in a], [row[:] for row in b]
    n, d = len(a), len(a[0])
    transform = [[Q(i == j) for j in range(n)] for i in range(n)]
    rank = 0
    for col in range(d):
        pivot = next((i for i in range(rank, n) if a[i][col]), None)
        if pivot is None:
            continue
        for matrix in (a, b, transform):
            matrix[rank], matrix[pivot] = matrix[pivot], matrix[rank]
        divisor = a[rank][col]
        for matrix in (a, b, transform):
            matrix[rank] = [v / divisor for v in matrix[rank]]
        for i in range(n):
            if i == rank:
                continue
            coefficient = a[i][col]
            if coefficient:
                for matrix in (a, b, transform):
                    matrix[i] = [x - coefficient * y
                                 for x, y in zip(matrix[i], matrix[rank])]
        rank += 1
        if rank == n:
            break
    return a, b, transform, rank


def solve_edit(guard_keys, edit_keys, residuals, *, features):
    """Minimum-Frobenius-norm Delta with G Delta^T=0, K Delta^T=R.

    Feasibility is exact. An incompatible result contains c with
    c^T [G;K] = 0 and c^T [0;R] != 0. Finite guard rows protect only
    their span. This oracle intentionally makes no floating-point claim.
    """
    if isinstance(features, bool) or not isinstance(features, int) or features <= 0:
        raise ValueError("features must be a positive integer")
    guard_keys, edit_keys, residuals = list(guard_keys), list(edit_keys), list(residuals)
    if not edit_keys or len(edit_keys) != len(residuals):
        raise ValueError("At least one edit key and one residual row per key required")
    outputs = len(residuals[0])
    if outputs == 0:
        raise ValueError("At least one output required")
    g = _matrix(guard_keys, features)
    k = _matrix(edit_keys, features)
    r = _matrix(residuals, outputs)
    a = g + k
    b = [[Q(0)] * outputs for _ in g] + r
    reduced, targets, transform, rank = _rref(a, b)
    for i in range(rank, len(a)):
        if any(targets[i]):
            return IncompatibleEdit(tuple(transform[i]), tuple(targets[i]))
    guard_rank = _rref(g, [[Q(0)] for _ in g])[3] if g else 0
    if rank:
        # The independent reduced rows span the same constraint row space.
        # Its Gram matrix is positive definite over exact rationals.
        independent = reduced[:rank]
        gram = [[sum(x * y for x, y in zip(left, right))
                 for right in independent] for left in independent]
        _, multipliers, _, gram_rank = _rref(gram, targets[:rank])
        if gram_rank != rank:
            raise ArithmeticError("Independent rows produced singular exact Gram")
        delta = tuple(tuple(sum(independent[i][j] * multipliers[i][out]
                                for i in range(rank))
                            for j in range(features)) for out in range(outputs))
    else:
        delta = tuple(tuple(Q(0) for _ in range(features)) for _ in range(outputs))
    return AdmissibleEdit(delta, guard_rank, rank, features - rank,
                          sum(v * v for row in delta for v in row))


def verify_result(guard_keys, edit_keys, residuals, result):
    """Independent direct equalities; no row reduction or optimization used.

    For feasible results this verifies the constraints only. Minimum norm
    follows from the derivation and can be separately checked by row-space
    membership. For infeasible results it verifies the explicit contradiction.
    """
    g, k = list(guard_keys), list(edit_keys)
    r = list(residuals)
    if not k or not r or len(k) != len(r):
        return False
    features, outputs = len(k[0]), len(r[0])
    if isinstance(result, AdmissibleEdit):
        if len(result.delta) != outputs or any(len(row) != features for row in result.delta):
            return False
        for key, target in zip(g + k, [[0] * len(r[0]) for _ in g] + r):
            actual = [sum(_scalar(x) * y for x, y in zip(key, row))
                      for row in result.delta]
            if actual != list(map(_scalar, target)):
                return False
        return True
    if isinstance(result, IncompatibleEdit):
        if len(result.coefficients) != len(g) + len(k):
            return False
        if len(result.target_contradiction) != outputs:
            return False
        a = g + k
        target = [[0] * len(r[0]) for _ in g] + r
        lhs = [sum(c * _scalar(row[j]) for c, row in zip(result.coefficients, a))
               for j in range(len(a[0]))]
        rhs = tuple(sum(c * _scalar(row[j]) for c, row in zip(result.coefficients, target))
                    for j in range(len(r[0])))
        return not any(lhs) and rhs == result.target_contradiction and any(rhs)
    return False
