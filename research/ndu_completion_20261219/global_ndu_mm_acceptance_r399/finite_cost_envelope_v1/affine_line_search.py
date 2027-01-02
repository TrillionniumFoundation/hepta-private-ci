"""Conditional monotone line search on one fixed finite affine scenario law.

The two endpoints are simplex weights over the same Scenario tuple.  No model,
physical joint-law admission, or paid-cost admission occurs here.
"""

from dataclasses import dataclass
from fractions import Fraction as Q

from affine_simplex import AffineSimplexRequest, _admit as _admit_affine
from affine_simplex import bound_affine_simplex
from finite_cost_envelope import MAX_OPERATIONS, _Arithmetic, _require


@dataclass(frozen=True)
class AffineLineSearchRequest:
    law_id: str
    beta: Q
    delta: Q
    start_weights: tuple
    end_weights: tuple
    scenarios: tuple
    step_precision_bits: int = 32
    risk_precision_bits: int = 32


def _admit(request, arithmetic, journal):
    _require(type(request) is AffineLineSearchRequest,
             "expected AffineLineSearchRequest")
    _require(type(request.step_precision_bits) is int
             and 0 <= request.step_precision_bits <= 64,
             "invalid step root precision")
    start = AffineSimplexRequest(
        request.law_id, request.beta, request.delta, request.start_weights,
        request.scenarios, request.risk_precision_bits)
    journal["start_admission_request"] = start
    _admit_affine(start, arithmetic)
    _require(type(request.end_weights) is tuple
             and len(request.end_weights) == len(request.start_weights),
             "end simplex dimension mismatch")
    total = Q(0)
    journal["end_weight_admission"] = {"accepted": [], "total": total}
    prefix = journal["end_weight_admission"]
    for index, weight in enumerate(request.end_weights):
        prefix["current"] = {"index": index, "weight": weight}
        arithmetic.check(weight, "end weight")
        _require(weight >= 0, "negative end simplex weight")
        total = arithmetic.add(total, weight)
        prefix["total"] = total
        prefix["accepted"].append(weight)
    _require(total == 1, "end simplex weights do not sum exactly to one")
    prefix["current"] = None


def _moments(request, arithmetic, journal):
    differences = []
    journal["weight_differences"] = differences
    for index, (start, end) in enumerate(zip(
            request.start_weights, request.end_weights)):
        journal["current_weight_difference"] = {
            "index": index, "start": start, "end": end}
        differences.append(arithmetic.sub(end, start))
    journal["current_weight_difference"] = None
    state = {"mean_a": Q(0), "mean_d": Q(0), "second_a": Q(0),
             "second_d": Q(0), "cross_ad": Q(0),
             "rows": [], "completed_rows": 0, "current_row": None}
    journal["moments"] = state
    for index, row in enumerate(request.scenarios):
        current = {"index": index, "scenario_id": row.scenario_id,
                   "probability": row.probability, "offset": row.offset,
                   "returns": row.returns, "a_prefix": row.offset,
                   "d_prefix": Q(0), "stage": "PAYOFF", "complete": False}
        state["rows"].append(current)
        state["current_row"] = current
        for coordinate, (start, difference, value) in enumerate(zip(
                request.start_weights, differences, row.returns)):
            current["coordinate"] = coordinate
            current["a_term"] = arithmetic.mul(start, value)
            current["a_prefix"] = arithmetic.add(
                current["a_prefix"], current["a_term"])
            current["d_term"] = arithmetic.mul(difference, value)
            current["d_prefix"] = arithmetic.add(
                current["d_prefix"], current["d_term"])
        a, d = current["a_prefix"], current["d_prefix"]
        current["stage"] = "MOMENTS"
        current["weighted_a"] = arithmetic.mul(row.probability, a)
        state["mean_a"] = arithmetic.add(state["mean_a"], current["weighted_a"])
        current["weighted_d"] = arithmetic.mul(row.probability, d)
        state["mean_d"] = arithmetic.add(state["mean_d"], current["weighted_d"])
        current["second_a_term"] = arithmetic.mul(current["weighted_a"], a)
        state["second_a"] = arithmetic.add(state["second_a"], current["second_a_term"])
        current["second_d_term"] = arithmetic.mul(current["weighted_d"], d)
        state["second_d"] = arithmetic.add(state["second_d"], current["second_d_term"])
        current["cross_term"] = arithmetic.mul(current["weighted_a"], d)
        state["cross_ad"] = arithmetic.add(state["cross_ad"], current["cross_term"])
        current.update(stage="COMPLETE", complete=True)
        state["completed_rows"] += 1
        state["current_row"] = None
    derived = {}
    journal["derived_moments"] = derived
    derived["mean_a_squared"] = arithmetic.mul(state["mean_a"], state["mean_a"])
    derived["q0"] = arithmetic.sub(state["second_a"], derived["mean_a_squared"])
    derived["m_squared"] = arithmetic.mul(state["mean_d"], state["mean_d"])
    derived["v"] = arithmetic.sub(state["second_d"], derived["m_squared"])
    derived["means_product"] = arithmetic.mul(state["mean_a"], state["mean_d"])
    derived["k"] = arithmetic.sub(state["cross_ad"], derived["means_product"])
    derived["m"] = state["mean_d"]
    _require(derived["q0"] >= 0 and derived["v"] >= 0,
             "negative exact line variance")
    return differences, derived


def _choose(request, moments, arithmetic, journal):
    choice = {"branch": None, "step_root_interval": None,
              "unconstrained_optimum_interval": None,
              "line_regret_upper": Q(0)}
    journal["choice"] = choice
    m, v, k = moments["m"], moments["v"], moments["k"]
    if request.beta == 0 or v == 0:
        if v == 0:
            _require(k == 0, "zero direction variance with nonzero covariance")
        choice.update(branch="LINEAR_OR_CONSTANT",
                      selected_x=Q(1) if m > 0 else Q(0))
        return choice
    coefficient = {}
    journal["coefficients"] = coefficient
    coefficient["negative_k"] = arithmetic.sub(Q(0), k)
    coefficient["x0"] = arithmetic.div(coefficient["negative_k"], v)
    coefficient["k_squared"] = arithmetic.mul(k, k)
    coefficient["k_squared_over_v"] = arithmetic.div(coefficient["k_squared"], v)
    coefficient["qmin"] = arithmetic.sub(moments["q0"], coefficient["k_squared_over_v"])
    _require(coefficient["qmin"] >= 0, "negative exact minimum line variance")
    coefficient["beta_squared"] = arithmetic.mul(request.beta, request.beta)
    coefficient["beta_squared_delta"] = arithmetic.mul(
        coefficient["beta_squared"], request.delta)
    coefficient["beta_squared_delta_v"] = arithmetic.mul(
        coefficient["beta_squared_delta"], v)
    coefficient["B"] = arithmetic.sub(
        coefficient["beta_squared_delta_v"], moments["m_squared"])
    if coefficient["B"] <= 0:
        _require(m != 0, "impossible zero mean in monotone branch")
        choice.update(branch="MONOTONE_POSITIVE" if m > 0 else "MONOTONE_NEGATIVE",
                      selected_x=Q(1) if m > 0 else Q(0))
        return choice
    if m == 0:
        raw_low = raw_high = coefficient["x0"]
        choice["branch"] = "ZERO_MEAN_INTERIOR_FORMULA"
    else:
        choice["branch"] = "CURVED_ROOT_FORMULA"
        coefficient["delta_plus_qmin"] = arithmetic.add(
            request.delta, coefficient["qmin"])
        coefficient["root_numerator"] = arithmetic.mul(
            moments["m_squared"], coefficient["delta_plus_qmin"])
        coefficient["root_denominator"] = arithmetic.mul(v, coefficient["B"])
        coefficient["root_radicand"] = arithmetic.div(
            coefficient["root_numerator"], coefficient["root_denominator"])
        roots = arithmetic.root(coefficient["root_radicand"],
                                request.step_precision_bits)
        choice["step_root_interval"] = roots
        if m > 0:
            raw_low = arithmetic.add(coefficient["x0"], roots[0])
            choice["unconstrained_lower"] = raw_low
            raw_high = arithmetic.add(coefficient["x0"], roots[1])
        else:
            raw_low = arithmetic.sub(coefficient["x0"], roots[1])
            choice["unconstrained_lower"] = raw_low
            raw_high = arithmetic.sub(coefficient["x0"], roots[0])
        choice["unconstrained_upper"] = raw_high
        coefficient["root_width"] = arithmetic.sub(roots[1], roots[0])
        coefficient["curvature_upper"] = arithmetic.mul(request.beta, v)
        coefficient["root_width_squared"] = arithmetic.mul(
            coefficient["root_width"], coefficient["root_width"])
        coefficient["twice_line_gap"] = arithmetic.mul(
            coefficient["curvature_upper"], coefficient["root_width_squared"])
        choice["line_regret_upper"] = arithmetic.div(
            coefficient["twice_line_gap"], Q(2))
    choice["unconstrained_optimum_interval"] = (raw_low, raw_high)
    clip = lambda value: max(Q(0), min(Q(1), value))
    choice["optimal_x_interval"] = (clip(raw_low), clip(raw_high))
    choice["selected_x"] = clip(raw_low)
    if choice["optimal_x_interval"][0] == choice["optimal_x_interval"][1]:
        choice["line_regret_upper"] = Q(0)
    return choice


def _checker_reservation(dimension, population, beta):
    if beta == 0:
        return population * (6 * dimension + 5) + 5 * dimension + 4
    return population * (6 * dimension + 5) + 10 * dimension + 14


def search_affine_line(request, *, journal):
    """Select rational weights, then call the unchanged full-simplex checker once."""
    _require(type(journal) is dict and not journal, "a fresh empty journal is required")
    journal.update(status="STARTED", request=request, stage="ADMISSION",
                   first_error=None, line_arithmetic={}, checker_journal=None,
                   physical_law_admitted=False, paid_cost_admitted=False,
                   physical_affine_execution_admitted=False,
                   scope="fixed_joint_affine_law_two_endpoint_monotone_line_search")
    arithmetic = _Arithmetic(journal["line_arithmetic"])
    try:
        _admit(request, arithmetic, journal)
        journal["stage"] = "LINE_MOMENTS"
        differences, moments = _moments(request, arithmetic, journal)
        journal["stage"] = "ANALYTIC_SELECTION"
        choice = _choose(request, moments, arithmetic, journal)
        selected = []
        journal["selected_weights_prefix"] = selected
        journal["stage"] = "SELECTED_WEIGHTS"
        for index, (start, difference) in enumerate(zip(request.start_weights, differences)):
            current = {"index": index, "start": start, "difference": difference}
            journal["current_selected_weight"] = current
            current["term"] = arithmetic.mul(choice["selected_x"], difference)
            current["weight"] = arithmetic.add(start, current["term"])
            selected.append(current["weight"])
        journal["current_selected_weight"] = None
        selected_request = AffineSimplexRequest(
            request.law_id, request.beta, request.delta, tuple(selected),
            request.scenarios, request.risk_precision_bits)
        journal["selected_request"] = selected_request
        reserved = _checker_reservation(len(selected), len(request.scenarios), request.beta)
        used = journal["line_arithmetic"]["checked_operations"]
        journal["joint_budget"] = {
            "cap": MAX_OPERATIONS, "line_before_checker": used,
            "checker_reserved": reserved, "post_checker_reserved": 1}
        _require(used + reserved + 1 <= MAX_OPERATIONS,
                 "joint line and checker arithmetic budget exhausted")
        journal["checker_journal"] = {}
        journal["stage"] = "FULL_SIMPLEX_CHECKER"
        checked = bound_affine_simplex(selected_request, journal=journal["checker_journal"])
        _require(checked is journal["checker_journal"], "checker return identity mismatch")
        _require(checked["checked_operations"] == reserved,
                 "unchanged checker arithmetic count mismatch")
        journal["stage"] = "FINAL_BOUNDS"
        journal["selected_ndu_interval"] = checked["ndu_interval"]
        journal["simplex_regret_upper"] = checked["regret_upper"]
        journal["line_optimum_ndu_upper"] = arithmetic.add(
            checked["ndu_interval"][1], choice["line_regret_upper"])
        journal["selected_weights"] = tuple(selected)
        journal["nondecrease_from_start"] = True
        journal["status"] = "CONDITIONAL_MONOTONE_LINE_SEARCH_COMPLETE"
        journal["stage"] = "COMPLETE"
        return journal
    except BaseException as error:
        journal["status"] = "FAILED_PREFIX_RETAINED"
        journal["first_error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        checker = journal["checker_journal"] or {}
        journal["total_checked_operations"] = (
            journal["line_arithmetic"]["checked_operations"]
            + checker.get("checked_operations", 0))
        journal["total_root_calls"] = (
            journal["line_arithmetic"]["root_calls"] + checker.get("root_calls", 0))
