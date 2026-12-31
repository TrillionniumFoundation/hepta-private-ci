"""Strict finite joint-model input and immutable sensitivity output types."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from .work import ONE, ZERO, Work, WorkSnapshot

MAX_STATES = 4
MAX_OBSERVATIONS = 4
MINUS_FOUR = Fraction(-4)
Vector = tuple[Fraction, ...]
Matrix = tuple[Vector, ...]
Cube = tuple[Matrix, ...]


@dataclass(frozen=True, slots=True)
class JointDirection:
    outcome_ids: tuple[str, ...]
    belief: Vector
    kernel: Cube  # [old_state][next_state][joint_observation]
    belief_direction: Vector
    kernel_direction: Cube
    critics: Cube  # [joint_observation][row][column] at parameter zero
    critic_direction: Cube  # affine coefficients, not a supplied belief gradient
    feasible_radius: Fraction


@dataclass(frozen=True, slots=True)
class BranchResult:
    outcome_id: str
    kind: str
    mass: Vector
    mass_direction: Vector
    probability: Fraction
    probability_direction: Fraction
    posterior: Vector | None
    critic_value: Fraction | None
    belief_gradient: Vector | None
    mass_adjoint_first: Vector | None
    mass_adjoint_second: Vector | None
    birth_posterior: Vector | None
    birth_critic_value: Fraction | None
    first: Fraction
    second: Fraction
    first_direction: Fraction
    second_direction: Fraction
    critic_explicit_direction: Fraction | None
    first_mass_direction: Fraction
    second_mass_direction: Fraction
    first_critic_direction: Fraction
    second_critic_direction: Fraction


@dataclass(frozen=True, slots=True)
class SensitivityResult:
    branches: tuple[BranchResult, ...]
    mean: Fraction
    second_moment: Fraction
    variance: Fraction
    mean_direction: Fraction
    second_moment_direction: Fraction
    variance_direction: Fraction
    work: WorkSnapshot
    execution_authority: str = "DENY_ALL"
    physical_calibration: None = None
    full_host_cost: None = None
    scope: str = "FINITE_AFFINE_QUADRATIC_CRITIC_ONLY"


def _vector(value: object, length: int, work: Work, code: str) -> None:
    work.require(type(value) is tuple and len(value) == length, code)


def _cube(value: object, outer: int, middle: int, inner: int,
          work: Work, code: str) -> None:
    _vector(value, outer, work, code)
    for matrix in value:
        _vector(matrix, middle, work, code)
        for row in matrix:
            _vector(row, inner, work, code)


def _unit(value: Fraction, work: Work, code: str) -> None:
    valid = work.compare(ZERO, value, "le")
    valid = work.compare(value, ONE, "le") and valid
    work.require(valid, code)


def validate(spec: JointDirection, work: Work) -> tuple[int, int]:
    work.require(type(spec) is JointDirection, "SPEC_TYPE")
    work.require(type(spec.belief) is tuple, "BELIEF_TUPLE")
    n = len(spec.belief)
    work.require(1 <= n <= MAX_STATES, "STATE_COUNT")
    _vector(spec.belief_direction, n, work, "BELIEF_DIRECTION_SHAPE")
    work.require(type(spec.outcome_ids) is tuple, "OUTCOME_TUPLE")
    y_count = len(spec.outcome_ids)
    work.require(1 <= y_count <= MAX_OBSERVATIONS, "OBSERVATION_COUNT")
    for name in spec.outcome_ids:
        work.require(
            type(name) is str and 1 <= len(name) <= 32 and name.isascii()
            and all(c.isalnum() or c in "_-" for c in name),
            "OUTCOME_ID",
        )
    work.require(len(set(spec.outcome_ids)) == y_count, "DUPLICATE_OUTCOME")
    _cube(spec.kernel, n, n, y_count, work, "KERNEL_SHAPE")
    _cube(spec.kernel_direction, n, n, y_count, work, "DIRECTION_SHAPE")
    _cube(spec.critics, y_count, n, n, work, "CRITIC_SHAPE")
    _cube(spec.critic_direction, y_count, n, n, work, "CRITIC_DIRECTION_SHAPE")
    radius = work.fraction(spec.feasible_radius)
    work.require(
        work.compare(ZERO, radius, "lt")
        and work.compare(radius, ONE, "le"),
        "FEASIBLE_RADIUS",
    )
    for value in spec.belief:
        work.fraction(value)
        _unit(value, work, "BELIEF_RANGE")
    for value in spec.belief_direction:
        work.fraction(value)
    for row in spec.kernel:
        for column in row:
            for value in column:
                work.fraction(value)
                _unit(value, work, "KERNEL_RANGE")
    for row in spec.kernel_direction:
        for column in row:
            for value in column:
                work.fraction(value)
    for matrix in spec.critics:
        for row in matrix:
            for value in row:
                work.fraction(value)
                valid = work.compare(MINUS_FOUR, value, "le")
                valid = work.compare(value, ZERO, "le") and valid
                work.require(valid, "CRITIC_RANGE")
    for matrix in spec.critic_direction:
        for row in matrix:
            for value in row:
                work.fraction(value)
    work.require(work.compare(work.total(spec.belief), ONE, "eq"),
                 "BELIEF_NORMALIZATION")
    work.require(work.compare(work.total(spec.belief_direction), ZERO, "eq"),
                 "BELIEF_TANGENT")
    for x in range(n):
        base = tuple(spec.kernel[x][j][y]
                     for j in range(n) for y in range(y_count))
        direction = tuple(spec.kernel_direction[x][j][y]
                          for j in range(n) for y in range(y_count))
        work.require(work.compare(work.total(base), ONE, "eq"),
                     "KERNEL_NORMALIZATION")
        work.require(work.compare(work.total(direction), ZERO, "eq"),
                     "KERNEL_TANGENT")
    for base, direction in zip(spec.belief, spec.belief_direction):
        endpoint = work.add(base, work.mul(radius, direction))
        _unit(endpoint, work, "BELIEF_ENDPOINT")
    for x in range(n):
        for j in range(n):
            for y in range(y_count):
                endpoint = work.add(
                    spec.kernel[x][j][y],
                    work.mul(radius, spec.kernel_direction[x][j][y]),
                )
                _unit(endpoint, work, "KERNEL_ENDPOINT")
    for y in range(y_count):
        for i in range(n):
            for j in range(n):
                endpoint = work.add(
                    spec.critics[y][i][j],
                    work.mul(radius, spec.critic_direction[y][i][j]),
                )
                valid = work.compare(MINUS_FOUR, endpoint, "le")
                valid = work.compare(endpoint, ZERO, "le") and valid
                work.require(valid, "CRITIC_ENDPOINT")
    return n, y_count
