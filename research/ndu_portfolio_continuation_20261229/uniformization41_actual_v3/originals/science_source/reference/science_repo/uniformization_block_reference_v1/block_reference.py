"""K=64 Taylor of [[hQ,hD],[0,hQ]]; no uniformization candidate imports."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from .reference_guard import Ledger, MAX_OPERATIONS, ReferenceWork

K = 64
ZERO = Fraction(0)
ONE = Fraction(1)
EIGHT = Fraction(8)
Matrix = tuple[tuple[Fraction, ...], ...]
IntervalMatrix = tuple[tuple[tuple[Fraction, Fraction], ...], ...]


@dataclass(frozen=True, slots=True)
class BlockReference:
    transition_center: Matrix
    direction_center: Matrix
    transition_intervals: IntervalMatrix
    direction_intervals: IntervalMatrix
    transition_norm_tail: Fraction
    direction_norm_tail: Fraction
    q_norm: Fraction
    d_norm: Fraction
    z: Fraction
    block_degree: int
    work: ReferenceWork
    authority: str = "DENY_ALL"


def _matrix(value: tuple, size: int, work: Ledger) -> Matrix:
    result = []
    for row in value:
        work.check(type(row) is tuple and len(row) == size, "REFERENCE_ROW")
        result.append(tuple(work.input(item) for item in row))
    return tuple(result)


def _admit(generator: object, direction: object, horizon: object,
           work: Ledger) -> tuple[Matrix, Matrix, Fraction]:
    work.check(type(generator) is tuple and 1 <= len(generator) <= 4,
               "REFERENCE_GENERATOR_SHAPE")
    size = len(generator)
    work.check(type(direction) is tuple and len(direction) == size,
               "REFERENCE_DIRECTION_SHAPE")
    q = _matrix(generator, size, work)
    d = _matrix(direction, size, work)
    h = work.input(horizon)
    work.check(work.compare(ZERO, h, "le"), "REFERENCE_HORIZON")
    for i in range(size):
        q_sum, d_sum = ZERO, ZERO
        for j in range(size):
            q_sum = work.binary("add", q_sum, q[i][j])
            d_sum = work.binary("add", d_sum, d[i][j])
        work.check(work.compare(q_sum, ZERO, "eq"), "REFERENCE_Q_ROW_SUM")
        work.check(work.compare(d_sum, ZERO, "eq"), "REFERENCE_D_ROW_SUM")
        for j in range(size):
            if i != j:
                work.check(work.compare(ZERO, q[i][j], "le"),
                           "REFERENCE_Q_OFFDIAGONAL")
    return q, d, h


def _norm(matrix: Matrix, work: Ledger) -> Fraction:
    largest = ZERO
    for row in matrix:
        total = ZERO
        for value in row:
            total = work.binary("add", total, work.absolute(value))
        if work.compare(largest, total, "lt"):
            largest = total
    return largest


def _identity(size: int) -> Matrix:
    return tuple(tuple(ONE if i == j else ZERO for j in range(size))
                 for i in range(size))


def _product(left: Matrix, right: Matrix, work: Ledger) -> Matrix:
    size = len(left)
    rows = []
    for i in range(size):
        row = []
        for j in range(size):
            value = ZERO
            for k in range(size):
                product = work.binary("mul", left[i][k], right[k][j])
                value = work.binary("add", value, product)
            row.append(value)
        rows.append(tuple(row))
    return tuple(rows)


def _tails(z: Fraction, hd_norm: Fraction,
           work: Ledger) -> tuple[Fraction, Fraction]:
    power, factorial = ONE, ONE
    f_base, p_base = ZERO, ZERO
    for degree in range(1, K + 2):
        power = work.binary("mul", power, z)
        factorial = work.binary("mul", factorial, Fraction(degree))
        if degree == K:
            f_base = work.binary("div", power, factorial)
        if degree == K + 1:
            p_base = work.binary("div", power, factorial)
        work.tail_terms_completed += 1
    p_denominator = work.binary(
        "sub", ONE, work.binary("div", z, Fraction(K + 2)))
    f_denominator = work.binary(
        "sub", ONE, work.binary("div", z, Fraction(K + 1)))
    p_tail = work.binary("div", p_base, p_denominator)
    f_tail = work.binary(
        "div", work.binary("mul", hd_norm, f_base), f_denominator)
    return p_tail, f_tail


def _intervals(center: Matrix, radius: Fraction,
               work: Ledger) -> IntervalMatrix:
    return tuple(tuple((work.binary("sub", value, radius),
                        work.binary("add", value, radius))
                       for value in row) for row in center)


def block_reference(generator: object, direction: object, horizon: object, *,
                    deadline_ns: int,
                    operation_limit: int = MAX_OPERATIONS) -> BlockReference:
    """No finite-difference, exp(), floating point, R powers or candidate Work."""
    work = Ledger(deadline_ns, operation_limit)
    q, d, h = _admit(generator, direction, horizon, work)
    size = len(q)
    q_norm, d_norm = _norm(q, work), _norm(d, work)
    z = work.binary("mul", h, q_norm)
    hd_norm = work.binary("mul", h, d_norm)
    work.check(work.compare(z, EIGHT, "le"), "REFERENCE_Z_CAP")
    a = tuple(tuple(work.binary("mul", h, value) for value in row) for row in q)
    b = tuple(tuple(work.binary("mul", h, value) for value in row) for row in d)
    block = tuple(a[i] + b[i] for i in range(size)) + tuple(
        (ZERO,) * size + a[i] for i in range(size))
    dimension = 2 * size
    term, total = _identity(dimension), _identity(dimension)
    for degree in range(1, K + 1):
        product = _product(term, block, work)
        term = tuple(tuple(work.binary("div", value, Fraction(degree))
                           for value in row) for row in product)
        total = tuple(tuple(work.binary("add", total[i][j], term[i][j])
                            for j in range(dimension))
                      for i in range(dimension))
        work.series_terms_completed += 1
    p_tail, f_tail = _tails(z, hd_norm, work)
    p_center = tuple(row[:size] for row in total[:size])
    f_center = tuple(row[size:] for row in total[:size])
    p_intervals = _intervals(p_center, p_tail, work)
    f_intervals = _intervals(f_center, f_tail, work)
    receipt = work.finish()
    result = BlockReference(p_center, f_center, p_intervals, f_intervals,
                            p_tail, f_tail, q_norm, d_norm, z, K, receipt)
    work.checkpoint()
    return result
