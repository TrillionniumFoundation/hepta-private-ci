"""Exact structural checks; these are host work, not additional model calls."""

from fractions import Fraction
from .q_contract import REFERENCE_KIND_NAMES, REFERENCE_KINDS
from .q_io import require


def matrix(value, size: int, code: str):
    require(type(value) is tuple and len(value) == size, code + "_ROWS")
    require(all(type(row) is tuple and len(row) == size for row in value), code + "_COLUMNS")
    require(all(type(x) is Fraction for row in value for x in row), code + "_FRACTIONS")


def norm(value):
    return max(sum(abs(x) for x in row) for row in value)


def candidate_checks(value, fixture, returned_type, deadline_ns: int) -> dict:
    require(type(value) is returned_type, "EXACT_CANDIDATE_RESULT_TYPE")
    size = len(fixture.generator)
    matrix(value.transition, size, "CANDIDATE_P")
    matrix(value.direction, size, "CANDIDATE_F")
    require(all(sum(row) == 1 and all(x >= 0 for x in row) for row in value.transition), "STOCHASTIC_P")
    require(all(sum(row) == 0 for row in value.direction), "ZERO_ROW_F")
    require(type(value.exp_negative_bracket) is tuple and len(value.exp_negative_bracket) == 2,
            "EXP_BRACKET_SHAPE")
    scalars = (value.row_total_variation_bound, value.direction_row_l1_bound,
               value.poisson_mass_lower, value.poisson_first_moment_lower,
               *value.exp_negative_bracket, value.rate, value.horizon)
    require(all(type(x) is Fraction for x in scalars), "CANDIDATE_SCALAR_TYPES")
    a, b = value.poisson_mass_lower, value.poisson_first_moment_lower
    x = fixture.rate * fixture.horizon
    lo, hi = value.exp_negative_bracket
    require(0 <= lo <= hi <= 1 and 0 <= a <= 1 and 0 <= b <= x, "CANDIDATE_MASSES")
    require(value.row_total_variation_bound == 1 - a, "TV_BOUND_FORMULA")
    require(value.direction_row_l1_bound == norm(fixture.direction) / fixture.rate * (x - b),
            "DIRECTION_BOUND_FORMULA")
    require(value.rate == fixture.rate and value.horizon == fixture.horizon, "FIXED_PARAMETERS")
    require(value.scope == "FINITE_AFFINE_CTMC_ONLY" and value.execution_permission == "DENY_ALL"
            and value.physical_cost is None and value.calibration_coverage is None, "CANDIDATE_SCOPE")
    work = value.work
    require(type(work.attempts) is int and 0 < work.attempts < 17000, "VALID_CANDIDATE_WORK_BOUND")
    require(work.attempts == sum(count for _, count in work.by_kind), "CANDIDATE_WORK_SUM")
    require(tuple(sorted(dict(work.by_kind).items())) == work.by_kind, "CANDIDATE_WORK_KINDS")
    require(all(type(n) is int and n > 0 for _, n in work.by_kind), "CANDIDATE_WORK_KIND_VALUES")
    require(work.completed_terms == fixture.poisson_cutoff + 1, "J_PLUS_ONE_TERMS")
    require(work.operation_limit == 65536 and work.deadline_ns == deadline_ns
            and 0 <= work.elapsed_ns < 5_000_000_000 and work.expired is False, "CANDIDATE_CALL_LIMITS")
    return {"passed": True, "states": size, "attempts": work.attempts,
            "completed_terms": work.completed_terms, "physical_cost": None,
            "qualification_arithmetic_in_candidate_work": False}


def reference_checks(value, fixture, returned_type, deadline_ns: int) -> dict:
    require(type(value) is returned_type, "EXACT_REFERENCE_RESULT_TYPE")
    size = len(fixture.generator)
    matrix(value.transition_center, size, "REFERENCE_P")
    matrix(value.direction_center, size, "REFERENCE_F")
    require(value.q_norm == norm(fixture.generator) and value.d_norm == norm(fixture.direction),
            "REFERENCE_INPUT_NORMS")
    require(value.z == fixture.horizon * value.q_norm and 0 <= value.z <= 8, "REFERENCE_Z")
    require(type(value.transition_norm_tail) is Fraction and type(value.direction_norm_tail) is Fraction
            and value.transition_norm_tail >= 0 and value.direction_norm_tail >= 0, "REFERENCE_TAILS")
    for center, intervals, tail in ((value.transition_center, value.transition_intervals, value.transition_norm_tail),
                                    (value.direction_center, value.direction_intervals, value.direction_norm_tail)):
        require(type(intervals) is tuple and len(intervals) == size, "REFERENCE_INTERVAL_ROWS")
        for row, interval_row in zip(center, intervals):
            require(type(interval_row) is tuple and len(interval_row) == size, "REFERENCE_INTERVAL_COLUMNS")
            for item, interval in zip(row, interval_row):
                require(type(interval) is tuple and len(interval) == 2
                        and all(type(x) is Fraction for x in interval)
                        and interval == (item - tail, item + tail), "REFERENCE_INTERVAL_EXACT")
    require(value.block_degree == 64 and value.authority == "DENY_ALL", "REFERENCE_SCOPE")
    work = value.work
    expected = tuple(zip(REFERENCE_KIND_NAMES, REFERENCE_KINDS[size]))
    require(work.by_kind == expected and work.attempts == work.completed_operations
            == fixture.reference_operations == sum(n for _, n in expected), "REFERENCE_WORK_EXACT")
    require(work.series_terms_completed == 64 and work.tail_terms_completed == 65, "REFERENCE_TERMS")
    require(work.operation_limit == 76000 and work.deadline_ns == deadline_ns
            and 0 <= work.elapsed_ns < 5_000_000_000 and work.expired is False, "REFERENCE_CALL_LIMITS")
    return {"passed": True, "states": size, "attempts": work.attempts,
            "series_terms": 64, "tail_terms": 65}
