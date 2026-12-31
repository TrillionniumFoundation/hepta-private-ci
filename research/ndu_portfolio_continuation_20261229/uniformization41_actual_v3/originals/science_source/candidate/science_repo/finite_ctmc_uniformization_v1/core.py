"""Finite CTMC lower-weight uniformization with exact rational error bounds."""
from __future__ import annotations
from dataclasses import dataclass
from fractions import Fraction
from .contract import FiniteGeneratorPath, Matrix, admit
from .work import Work, WorkSnapshot, ZERO, ONE


@dataclass(frozen=True, slots=True)
class UniformizedDirection:
    transition: Matrix
    direction: Matrix
    row_total_variation_bound: Fraction
    direction_row_l1_bound: Fraction
    poisson_mass_lower: Fraction
    poisson_first_moment_lower: Fraction
    exp_negative_bracket: tuple[Fraction, Fraction]
    rate: Fraction
    horizon: Fraction
    work: WorkSnapshot
    scope: str = "FINITE_AFFINE_CTMC_ONLY"
    physical_cost: None = None
    calibration_coverage: None = None
    execution_permission: str = "DENY_ALL"


def _small_integer(value: int, work: Work) -> Fraction:
    work.tick("small_integer_fraction")
    return Fraction(value)


def _identity(size: int) -> Matrix:
    return tuple(tuple(ONE if i == j else ZERO for j in range(size))
                 for i in range(size))


def _zero(size: int) -> Matrix:
    return tuple(tuple(ZERO for _ in range(size)) for _ in range(size))


def _matmul(left: Matrix, right: Matrix, work: Work) -> Matrix:
    size = len(left)
    return tuple(tuple(work.total(tuple(work.mul(left[i][k], right[k][j])
                                      for k in range(size)))
                       for j in range(size)) for i in range(size))


def _accumulate(target: Matrix, scalar: Fraction, source: Matrix, work: Work) -> Matrix:
    return tuple(tuple(work.add(a, work.mul(scalar, b))
                       for a, b in zip(row_a, row_b))
                 for row_a, row_b in zip(target, source))


def _negative_exp_bracket(x: Fraction, odd_degree: int, work: Work
                          ) -> tuple[Fraction, Fraction]:
    term = partial = ONE
    previous_even = ONE
    for k in range(1, odd_degree + 1):
        term = work.div(work.mul(term, x), _small_integer(k, work))
        if k % 2:
            previous_even = partial
            partial = work.sub(partial, term)
        else:
            partial = work.add(partial, term)
    lower = ZERO if work.compare(partial, ZERO, "lt") else partial
    upper = ONE if work.compare(ONE, previous_even, "lt") else previous_even
    work.require(work.compare(ZERO, lower, "le")
                 and work.compare(lower, upper, "le")
                 and work.compare(upper, ONE, "le"), "EXPONENTIAL_BRACKET")
    return lower, upper


def _row_l1_norm(matrix: Matrix, work: Work) -> Fraction:
    maximum = ZERO
    for row in matrix:
        absolute = tuple(work.sub(ZERO, x) if work.compare(x, ZERO, "lt")
                         else x for x in row)
        total = work.total(absolute)
        if work.compare(maximum, total, "lt"):
            maximum = total
    return maximum


def semigroup_direction(value: FiniteGeneratorPath, *, deadline_ns: int,
                        operation_limit: int = 65536) -> UniformizedDirection:
    work = Work(deadline_ns, operation_limit)
    path = admit(value, work)
    size = len(path.generator)
    unit = _identity(size)
    transition_step = tuple(tuple(work.add(unit[i][j],
        work.div(path.generator[i][j], path.rate)) for j in range(size))
        for i in range(size))
    direction_step = tuple(tuple(work.div(x, path.rate) for x in row)
                           for row in path.direction)
    x = work.mul(path.rate, path.horizon)
    lower, upper = _negative_exp_bracket(x, path.taylor_odd_degree, work)
    power, directional_power = unit, _zero(size)
    transition, derivative = _zero(size), _zero(size)
    factor, mass, first_moment = ONE, ZERO, ZERO
    for k in range(path.poisson_cutoff + 1):
        weight = work.mul(lower, factor)
        mass = work.add(mass, weight)
        first_moment = work.add(first_moment,
                                work.mul(_small_integer(k, work), weight))
        transition = _accumulate(transition, weight, power, work)
        derivative = _accumulate(derivative, weight, directional_power, work)
        work.completed_terms += 1
        if k < path.poisson_cutoff:
            next_direction = _accumulate(
                _matmul(directional_power, transition_step, work), ONE,
                _matmul(power, direction_step, work), work)
            power = _matmul(power, transition_step, work)
            directional_power = next_direction
            factor = work.div(work.mul(factor, x), _small_integer(k + 1, work))
    work.require(work.compare(ZERO, mass, "le")
                 and work.compare(mass, ONE, "le"), "LOWER_POISSON_MASS")
    work.require(work.compare(ZERO, first_moment, "le")
                 and work.compare(first_moment, x, "le"), "LOWER_POISSON_FIRST_MOMENT")
    residual = work.sub(ONE, mass)
    transition = _accumulate(transition, residual, unit, work)
    missing_first_moment = work.sub(x, first_moment)
    derivative_error = work.mul(work.div(_row_l1_norm(path.direction, work), path.rate),
                                missing_first_moment)
    for row in transition:
        work.require(work.compare(work.total(row), ONE, "eq"), "OUTPUT_ROW_SUM")
        for p in row:
            work.require(work.compare(ZERO, p, "le"), "OUTPUT_NEGATIVE_PROBABILITY")
    for row in derivative:
        work.require(work.compare(work.total(row), ZERO, "eq"), "OUTPUT_DIRECTION_ROW_SUM")
    return UniformizedDirection(transition, derivative, residual, derivative_error,
                                mass, first_moment, (lower, upper),
                                path.rate, path.horizon, work.finish())
