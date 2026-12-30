"""Exact one-dimensional convex surrogate; no model or numerical array imports."""
from fractions import Fraction as F


def rational(value):
    if type(value) is int or isinstance(value, (F, str)):
        return F(value)
    raise TypeError("explicit integer, rational string or Fraction required")


def prepare_problem(quadratic, hinges, head_penalty):
    if len(quadratic) != 3:
        raise ValueError("quadratic must be q2,q1,q0")
    q2, q1, q0 = map(rational, quadratic)
    c = rational(head_penalty)
    if min(q0, q2) < 0 or q1*q1 > 4*q0*q2 or c <= 0:
        raise ValueError("nonnegative norm quadratic and positive head penalty required")
    groups = []
    for weight, lines in hinges:
        weight = rational(weight)
        if weight < 0:
            raise ValueError("negative hinge weight")
        parsed = [(F(0), F(0))]
        for intercept, slope in lines:
            parsed.append((rational(intercept), rational(slope)))
        groups.append((weight, tuple(parsed)))
    return (q2, q1, q0), tuple(groups), c


def hinge_value_and_slopes(u, lines):
    values = [intercept+slope*u for intercept, slope in lines]
    maximum = max(values)
    slopes = [slope for value, (_, slope) in zip(values, lines) if value == maximum]
    if maximum < 0:
        raise ArithmeticError("zero hinge branch missing")
    return maximum, min(slopes), max(slopes)


def body_value(u, problem):
    u = rational(u)
    (q2, q1, q0), hinges, _ = problem
    result = q2*u*u+q1*u+q0
    for weight, lines in hinges:
        value, _, _ = hinge_value_and_slopes(u, lines)
        result += weight*value*value
    return result


def value_and_slopes(u, problem):
    u = rational(u)
    if not 0 < u <= 1:
        raise ValueError("scale reciprocal outside (0,1]")
    (q2, q1, q0), hinges, c = problem
    value = q2*u*u+q1*u+q0+c*(1/u-1)**2
    low = high = 2*q2*u+q1+2*c*(u-1)/(u**3)
    for weight, lines in hinges:
        k, left, right = hinge_value_and_slopes(u, lines)
        value += weight*k*k
        low += 2*weight*k*left
        high += 2*weight*k*right
    if low > high or value < 0:
        raise ArithmeticError("convex norm-function invariants failed")
    return value, low, high


def minimize_surrogate(quadratic, hinges, head_penalty, steps=128):
    if type(steps) is not int or steps < 1:
        raise ValueError("fixed positive integer iteration budget required")
    problem = prepare_problem(quadratic, hinges, head_penalty)
    endpoint_value, endpoint_left, _ = value_and_slopes(F(1), problem)

    def result(low, high, lower, upper, completed, exact, reason):
        if not 0 < low <= high <= 1 or not 0 <= lower <= upper:
            raise ArithmeticError("optimizer or objective enclosure invalid")
        return {
            "u_lower": low, "u_upper": high, "chosen_u": high, "head_scale": 1/high,
            "minimum_objective_lower": lower, "candidate_objective": upper,
            "optimum_gap_upper": upper-lower, "steps": completed,
            "exact_optimizer": exact, "termination": reason,
            "body_normalized_norm_squared_upper": max(body_value(F(0), problem),
                                                       body_value(F(1), problem)),
            "physical_mapping_verified_by_this_function": False,
            "scope": "Exact optimizer bounds for the supplied rational surrogate only."
        }

    if endpoint_left <= 0:
        return result(F(1), F(1), endpoint_value, endpoint_value, 0, True, "boundary_minimum")
    low, high = F(0), F(1)
    completed = 0
    for _ in range(steps):
        completed += 1
        middle = (low+high)/2
        value, left, right = value_and_slopes(middle, problem)
        if left <= 0 <= right:
            return result(middle, middle, value, value, completed, True, "zero_in_subgradient")
        if right < 0:
            low = middle
        elif left > 0:
            high = middle
        else:
            raise ArithmeticError("subgradient partition failed")
    if low <= 0:
        raise ArithmeticError("fixed precision did not isolate a positive lower endpoint")
    vl, _, gl = value_and_slopes(low, problem)
    vh, gh, _ = value_and_slopes(high, problem)
    if not gl < 0 < gh:
        raise ArithmeticError("endpoint subgradient bracket failed")
    intercept_l, intercept_h = vl-gl*low, vh-gh*high
    intersection = (intercept_l-intercept_h)/(gh-gl)
    if not low <= intersection <= high:
        raise ArithmeticError("support-line intersection outside bracket")
    lower_l = gl*intersection+intercept_l
    lower_h = gh*intersection+intercept_h
    if lower_l != lower_h:
        raise ArithmeticError("support-line equality failed")
    out = result(low, high, max(F(0), lower_l), vh, completed, False, "fixed_budget")
    simple_gap = gh*(high-low)
    if not 0 <= out["optimum_gap_upper"] <= simple_gap:
        raise ArithmeticError("support gap exceeds simple subgradient gap")
    out["simple_subgradient_gap_upper"] = simple_gap
    out["support_intersection"] = intersection
    return out


def real_energy_gap_bound(solution, epsilon_normalized_upper, body_norm_normalized_upper):
    error = rational(epsilon_normalized_upper)
    body = rational(body_norm_normalized_upper)
    if min(error, body) < 0 or body*body < solution["body_normalized_norm_squared_upper"]:
        raise ValueError("nonnegative inverse error and valid endpoint body bound required")
    discrepancy = 2*body*error+error*error
    return {
        "uniform_energy_discrepancy_upper": discrepancy,
        "same_family_real_energy_suboptimality_upper": solution["optimum_gap_upper"]+2*discrepancy,
        "candidate_real_energy_lower": max(F(0), solution["candidate_objective"]-discrepancy),
        "candidate_real_energy_upper": solution["candidate_objective"]+discrepancy,
        "physical_mapping_verified_by_this_function": False,
        "scope": "Conditional on the exact physical surrogate identity and the supplied inverse-error upper bound."
    }
