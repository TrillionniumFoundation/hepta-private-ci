"""Admit an immutable affine finite-generator path under a fixed uniformization rate."""
from __future__ import annotations
from dataclasses import dataclass
from fractions import Fraction
from .work import Work, ZERO, ONE, FOUR

Matrix = tuple[tuple[Fraction, ...], ...]


@dataclass(frozen=True, slots=True)
class FiniteGeneratorPath:
    generator: Matrix
    direction: Matrix
    rate: Fraction
    horizon: Fraction
    feasible_step: Fraction
    poisson_cutoff: int = 16
    taylor_odd_degree: int = 17


def _matrix(value: object, size: int, work: Work) -> Matrix:
    work.require(type(value) is tuple and len(value) == size, "MATRIX_ROWS")
    rows = []
    for row in value:
        work.require(type(row) is tuple and len(row) == size, "MATRIX_COLUMNS")
        rows.append(tuple(work.fraction(x) for x in row))
    return tuple(rows)


def admit(value: object, work: Work) -> FiniteGeneratorPath:
    work.require(type(value) is FiniteGeneratorPath, "PATH_TYPE")
    work.require(type(value.generator) is tuple, "GENERATOR_TUPLE")
    size = len(value.generator)
    work.require(1 <= size <= 4, "STATE_DIMENSION")
    generator = _matrix(value.generator, size, work)
    direction = _matrix(value.direction, size, work)
    rate = work.fraction(value.rate)
    horizon = work.fraction(value.horizon)
    step = work.fraction(value.feasible_step)
    work.require(work.compare(ZERO, rate, "lt"), "POSITIVE_FIXED_RATE")
    work.require(work.compare(ZERO, horizon, "le"), "NONNEGATIVE_FIXED_HORIZON")
    work.require(work.compare(ZERO, step, "lt") and work.compare(step, ONE, "le"),
                 "FEASIBLE_STEP_RANGE")
    work.require(type(value.poisson_cutoff) is int
                 and 0 <= value.poisson_cutoff <= 32, "POISSON_CUTOFF")
    work.require(type(value.taylor_odd_degree) is int
                 and 1 <= value.taylor_odd_degree <= 31
                 and value.taylor_odd_degree % 2 == 1, "ODD_TAYLOR_DEGREE")
    work.require(work.compare(work.mul(rate, horizon), FOUR, "le"), "POISSON_MEAN_CAP")
    for i in range(size):
        endpoint = tuple(work.add(q, work.mul(step, d))
                         for q, d in zip(generator[i], direction[i]))
        work.require(work.compare(work.total(generator[i]), ZERO, "eq"),
                     "GENERATOR_ROW_SUM")
        work.require(work.compare(work.total(direction[i]), ZERO, "eq"),
                     "DIRECTION_ROW_SUM")
        work.require(work.compare(work.total(endpoint), ZERO, "eq"),
                     "ENDPOINT_ROW_SUM")
        for j in range(size):
            if i != j:
                work.require(work.compare(ZERO, generator[i][j], "le"),
                             "GENERATOR_OFFDIAGONAL")
                work.require(work.compare(ZERO, endpoint[j], "le"),
                             "ENDPOINT_OFFDIAGONAL")
        work.require(work.compare(work.sub(ZERO, generator[i][i]), rate, "le"),
                     "GENERATOR_EXIT_ABOVE_FIXED_RATE")
        work.require(work.compare(work.sub(ZERO, endpoint[i]), rate, "le"),
                     "ENDPOINT_EXIT_ABOVE_FIXED_RATE")
    return FiniteGeneratorPath(generator, direction, rate, horizon, step,
                               value.poisson_cutoff, value.taylor_odd_degree)
