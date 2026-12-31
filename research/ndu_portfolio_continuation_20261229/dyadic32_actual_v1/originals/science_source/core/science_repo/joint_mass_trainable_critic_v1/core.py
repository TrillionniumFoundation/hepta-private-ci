"""Exact moment sensitivity with an affine quadratic critic direction."""

from __future__ import annotations

from fractions import Fraction

from .contract import (
    BranchResult, JointDirection, Matrix, SensitivityResult, Vector, validate,
)
from .work import MAX_OPERATIONS, ONE, TWO, ZERO, Work


def _posterior(mass: Vector, probability: Fraction, work: Work) -> Vector:
    value = tuple(work.div(x, probability) for x in mass)
    for x in value:
        work.require(work.compare(ZERO, x, "le"), "INTERNAL_POSTERIOR_SIGN")
    work.require(work.compare(work.total(value), ONE, "eq"),
                 "INTERNAL_POSTERIOR_MASS")
    return value


def _form(posterior: Vector, coefficients: Matrix,
          work: Work) -> Fraction:
    value = ZERO
    for i, left in enumerate(posterior):
        for j, right in enumerate(posterior):
            term = work.mul(work.mul(left, coefficients[i][j]), right)
            value = work.add(value, term)
    return value


def _quadratic(posterior: Vector, coefficients: Matrix,
               work: Work) -> Fraction:
    value = _form(posterior, coefficients, work)
    work.require(
        work.compare(Fraction(-4), value, "le")
        and work.compare(value, ZERO, "le"),
        "INTERNAL_CRITIC_RANGE",
    )
    return value


def _gradient(posterior: Vector, coefficients: Matrix, work: Work) -> Vector:
    result = []
    for i in range(len(posterior)):
        value = ZERO
        for j, weight in enumerate(posterior):
            symmetric = work.add(coefficients[i][j], coefficients[j][i])
            value = work.add(value, work.mul(symmetric, weight))
        result.append(value)
    return tuple(result)


def _masses(spec: JointDirection, n: int, y: int, work: Work
            ) -> tuple[Vector, Vector]:
    mass, direction = [], []
    for j in range(n):
        current, change = ZERO, ZERO
        for x in range(n):
            current = work.add(
                current, work.mul(spec.belief[x], spec.kernel[x][j][y]))
            change = work.add(change, work.add(
                work.mul(spec.belief_direction[x], spec.kernel[x][j][y]),
                work.mul(spec.belief[x], spec.kernel_direction[x][j][y]),
            ))
        mass.append(current)
        direction.append(change)
    return tuple(mass), tuple(direction)


def _branch(spec: JointDirection, n: int, y: int, work: Work) -> BranchResult:
    mass, change = _masses(spec, n, y, work)
    q, dq = work.total(mass), work.total(change)
    for value in mass:
        work.require(work.compare(ZERO, value, "le"), "INTERNAL_MASS_SIGN")
    work.require(work.compare(q, ONE, "le"), "INTERNAL_PROBABILITY_RANGE")
    if work.compare(ZERO, q, "lt"):
        posterior = _posterior(mass, q, work)
        v = _quadratic(posterior, spec.critics[y], work)
        r = _form(posterior, spec.critic_direction[y], work)
        gradient = _gradient(posterior, spec.critics[y], work)
        posterior_gradient = work.dot(posterior, gradient)
        centered = work.sub(v, posterior_gradient)
        psi1 = tuple(work.add(g, centered) for g in gradient)
        twice_v = work.mul(TWO, v)
        v_squared = work.mul(v, v)
        second_offset = work.sub(
            v_squared, work.mul(twice_v, posterior_gradient))
        psi2 = tuple(work.add(work.mul(twice_v, g), second_offset)
                     for g in gradient)
        first, second = work.mul(q, v), work.mul(q, v_squared)
        mass_first = work.dot(psi1, change)
        mass_second = work.dot(psi2, change)
        critic_first = work.mul(q, r)
        critic_second = work.mul(twice_v, critic_first)
        d_first = work.add(mass_first, critic_first)
        d_second = work.add(mass_second, critic_second)
        return BranchResult(
            spec.outcome_ids[y], "POSITIVE_MASS", mass, change, q, dq,
            posterior, v, gradient, psi1, psi2, None, None,
            first, second, d_first, d_second,
            r, mass_first, mass_second, critic_first, critic_second,
        )
    work.require(work.compare(q, ZERO, "eq"), "INTERNAL_NEGATIVE_MASS")
    for value in change:
        work.require(work.compare(ZERO, value, "le"),
                     "INTERNAL_SUPPORT_DIRECTION")
    if work.compare(ZERO, dq, "lt"):
        birth = _posterior(change, dq, work)
        birth_value = _quadratic(birth, spec.critics[y], work)
        mass_first = work.mul(dq, birth_value)
        mass_second = work.mul(dq, work.mul(birth_value, birth_value))
        return BranchResult(
            spec.outcome_ids[y], "FIRST_ORDER_SUPPORT_BIRTH", mass, change,
            q, dq, None, None, None, None, None, birth, birth_value,
            ZERO, ZERO, mass_first, mass_second,
            None, mass_first, mass_second, ZERO, ZERO,
        )
    work.require(work.compare(dq, ZERO, "eq"), "INTERNAL_ZERO_DIRECTION")
    return BranchResult(
        spec.outcome_ids[y], "ZERO_FIRST_ORDER_MASS", mass, change, q, dq,
        None, None, None, None, None, None, None, ZERO, ZERO, ZERO, ZERO,
        None, ZERO, ZERO, ZERO, ZERO,
    )


def directional_moments(spec: JointDirection, *, deadline_ns: int,
                        operation_limit: int = MAX_OPERATIONS
                        ) -> SensitivityResult:
    """Return a complete immutable result, or raise with work metadata.

    b(t)=b+t*db, K(t)=K+t*dK and C(t)=C+t*dC share one feasible radius.
    Both critic endpoints lie in [-4,0]; its explicit direction is included.
    No derivative of a probability normalization map is silently omitted:
    this API receives its already-normalized tangent and checks feasibility.
    """
    work = Work(deadline_ns, operation_limit)
    n, y_count = validate(spec, work)
    branches = []
    for y in range(y_count):
        complete = _branch(spec, n, y, work)
        branches.append(complete)
        work.completed_branches += 1
    work.require(work.compare(
        work.total(tuple(row.probability for row in branches)), ONE, "eq"),
        "INTERNAL_JOINT_NORMALIZATION")
    work.require(work.compare(
        work.total(tuple(row.probability_direction for row in branches)),
        ZERO, "eq"), "INTERNAL_JOINT_TANGENT")
    mean = work.total(tuple(row.first for row in branches))
    second = work.total(tuple(row.second for row in branches))
    d_mean = work.total(tuple(row.first_direction for row in branches))
    d_second = work.total(tuple(row.second_direction for row in branches))
    variance = work.sub(second, work.mul(mean, mean))
    d_variance = work.sub(d_second, work.mul(work.mul(TWO, mean), d_mean))
    work.require(work.compare(ZERO, variance, "le"),
                 "INTERNAL_NEGATIVE_VARIANCE")
    work.require(
        work.compare(Fraction(-4), mean, "le")
        and work.compare(mean, ZERO, "le"), "INTERNAL_MEAN_RANGE")
    receipt = work.finish()
    return SensitivityResult(
        tuple(branches), mean, second, variance, d_mean, d_second,
        d_variance, receipt,
    )
