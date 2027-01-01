"""Outward finite-tree NDU and an attaining lower policy, on the frozen profile."""
from dataclasses import dataclass
from finite_census_interval_v2 import interval_fixed as f
from finite_census_interval_v2.elementary import inverse
from .tree_contract import validate, VALUE_BOX, MAX_HORIZON

WORK = {"solves": 0, "action_backups": 0, "risk_point_calls": 0,
        "probability_terms": 0}

@dataclass(frozen=True)
class NodeResult:
    value: f.Interval
    chosen_action: int | None
    action_values: tuple

@dataclass(frozen=True)
class Solution:
    nodes: tuple
    policy: tuple

def _point_risk(units, branches):
    """Exact-law moment enclosures for a vector of known grid endpoints."""
    WORK["risk_point_calls"] += 1
    mean, second = f.ZERO, f.ZERO
    for value, branch in zip(units, branches):
        if type(value) is not int or not -4 * f.SCALE <= value <= 0:
            raise ValueError("risk endpoint outside the monotonicity box")
        weight = f.rational(branch.numerator, branch.denominator)
        point = f.point(value)
        mean = f.add(mean, f.mul(weight, point))
        second = f.add(second, f.mul(weight, f.square(point)))
        WORK["probability_terms"] += 1
    mean = f.intersect(mean, VALUE_BOX)
    second = f.intersect(second, f.Interval(0, 16 * f.SCALE))
    mean_square = f.square(mean)
    variance = f.Interval(max(0, second.lo - mean_square.hi),
                          min(4 * f.SCALE, second.hi - mean_square.lo))
    penalty = f.mul(f.BETA, f.sub(f.sqrt_bounds(f.add(f.ONE, variance)), f.ONE))
    # The moment rectangle can include incoherent corners. The true risk lies
    # in this box by coordinate monotonicity, so this intersection is sound.
    return f.intersect(f.sub(mean, penalty), VALUE_BOX)

def _backup(action, children):
    low = _point_risk(tuple(x.lo for x in children), action.branches)
    high = _point_risk(tuple(x.hi for x in children), action.branches)
    target = f.Interval(low.lo - action.fee.hi, high.hi - action.fee.lo)
    WORK["action_backups"] += 1
    return f.intersect(inverse(target), VALUE_BOX)

def solve(problem):
    """Every output L bounds one constructed policy; U bounds the tree optimum."""
    problem, levels = validate(problem)
    WORK["solves"] += 1
    results = [None] * len(problem.nodes)
    for index in sorted(range(len(problem.nodes)), key=lambda i: levels[i], reverse=True):
        node = problem.nodes[index]
        if node.terminal is not None:
            results[index] = NodeResult(node.terminal, None, ())
            continue
        action_values = tuple(_backup(action, tuple(results[b.child].value
                                      for b in action.branches))
                              for action in node.actions)
        chosen = max(range(len(action_values)), key=lambda i: action_values[i].lo)
        lower = action_values[chosen].lo
        upper = max(value.hi for value in action_values)
        results[index] = NodeResult(f.Interval(lower, upper), chosen, action_values)
    return Solution(tuple(results), tuple(row.chosen_action for row in results))

def model_error_bound(terminal_error, probability_tv_errors, deterministic_fee_errors):
    """Propagate externally justified common-tree model bounds; no calibration."""
    if (type(probability_tv_errors) is not tuple or type(deterministic_fee_errors) is not tuple
            or len(probability_tv_errors) != len(deterministic_fee_errors)
            or len(probability_tv_errors) > MAX_HORIZON):
        raise ValueError("one bounded error pair per common-tree layer required")
    def bounded(value, maximum):
        if type(value) is not f.Interval or value.lo < 0 or value.hi > maximum:
            raise ValueError("known nonnegative model-error enclosure required")
        return value
    error = bounded(terminal_error, 4 * f.SCALE)
    for value in probability_tv_errors:
        bounded(value, f.SCALE)
    for value in deterministic_fee_errors:
        bounded(value, f.RATE.lo)
    contraction = f.div(f.ONE, f.add(f.ONE, f.sub(f.RHO, f.LAMBDA)))
    law_factor = f.add(f.rational(4), f.mul(f.BETA, f.rational(8)))
    for tv, fee in reversed(tuple(zip(probability_tv_errors, deterministic_fee_errors))):
        error = f.mul(contraction, f.add(error, f.add(f.mul(law_factor, tv), fee)))
        error = f.Interval(0, min(4 * f.SCALE, error.hi))
    return f.Interval(0, error.hi)

def transferred_regret(root_interval, common_tree_model_error):
    """Upper regret for the same feasible policy in two explicitly aligned trees."""
    if (type(root_interval) is not f.Interval or root_interval.lo < -4 * f.SCALE
            or root_interval.hi > 0 or type(common_tree_model_error) is not f.Interval
            or common_tree_model_error.lo < 0 or common_tree_model_error.hi > 4 * f.SCALE):
        raise ValueError("known in-domain value and model-error bounds required")
    return f.Interval(0, min(4 * f.SCALE, root_interval.hi - root_interval.lo
                            + 2 * common_tree_model_error.hi))
