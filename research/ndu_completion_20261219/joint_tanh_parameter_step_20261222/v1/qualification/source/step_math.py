"""One declared masked dyadic proposal and exact transfer inequalities."""
from fractions import Fraction as F
import math

MASK = (1, 1, 1, 1, 0, 0, 0)
RADIUS_TEXT = "1/64"
MAX_RECORD_BITS = 2097152


def require(ok, label):
    if not ok:
        raise ValueError(label)


def rational(value):
    if type(value) is float:
        require(math.isfinite(value), "finite_binary64")
        return F.from_float(value)
    if type(value) is int or type(value) is F:
        return F(value)
    raise TypeError("explicit_integer_fraction_or_binary64")


def exact_record(value):
    value = rational(value)
    require(max(abs(value.numerator).bit_length(), value.denominator.bit_length())
            <= MAX_RECORD_BITS, "exact_record_bit_limit")
    return {"numerator_hex": hex(value.numerator),
            "denominator_hex": hex(value.denominator)}


def interval_record(value):
    return {"lower": exact_record(value.lower()), "upper": exact_record(value.upper())}


def bound_record(value):
    return {key: exact_record(getattr(value, key)) for key in ("lo", "hi", "B", "L")}


def power_two_floor(value):
    """Largest positive power of two <= value; not a search over objectives."""
    value = rational(value)
    require(value > 0, "positive_dyadic_cap")
    exponent = value.numerator.bit_length() - value.denominator.bit_length()
    out = F(1 << exponent) if exponent >= 0 else F(1, 1 << (-exponent))
    if out > value:
        exponent -= 1
        out /= 2
    require(out <= value < 2 * out, "exact_power_two_floor")
    return out, exponent


def gradient_errors(gradient, intervals):
    require(len(gradient) == len(intervals) == 7, "seven_gradient_coordinates")
    g = tuple(rational(float(value)) for value in gradient)
    eps = tuple(max(abs(value - enclosure.lower()), abs(value - enclosure.upper()))
                for value, enclosure in zip(g, intervals))
    return g, eps


def propose(theta, gradient, eps, curvature, radius):
    """Exactly one power-of-two step; actual stored F64 displacement is measured."""
    old = tuple(float(value) for value in theta)
    require(len(old) == len(gradient) == len(eps) == 7, "seven_proposal_coordinates")
    require(all(math.isfinite(value) for value in old), "finite_initial_coordinates")
    radius, curvature = rational(radius), rational(curvature)
    require(radius > 0 and curvature >= 0 and all(e >= 0 for e in eps),
            "nonnegative_verified_bound_data")
    active = tuple(g if enabled else F(0) for g, enabled in zip(gradient, MASK))
    square = sum((g * g for g in active), F(0))
    l1 = sum((abs(g) for g in active), F(0))
    error = sum((e * abs(g) for e, g in zip(eps, active)), F(0))
    certified_linear = square - error
    step = F(0)
    exponent = None
    cap = None
    reason = "zero_active_gradient" if square == 0 else "nonpositive_certified_linear"
    if square > 0 and certified_linear > 0:
        require(l1 > 0, "nonzero_active_l1")
        radius_cap = radius / (2 * l1)
        cap = radius_cap if curvature == 0 else min(
            radius_cap, certified_linear / (curvature * square))
        step, exponent = power_two_floor(cap)
        reason = "one_dyadic_proposal"
    # A single exact dyadic sum followed by actual Python binary64 conversion.
    # No backtracking, alternate coordinate mask, or changed starting case.
    new = tuple(float(rational(value) + step * g) if enabled else value
                for value, g, enabled in zip(old, active, MASK))
    require(all(math.isfinite(value) for value in new), "finite_actual_proposal")
    displacement = tuple(rational(after) - rational(before) for before, after in zip(old, new))
    require(all(abs(s) <= radius for s in displacement), "actual_step_inside_common_box")
    require(all(old[i].hex() == new[i].hex() for i in (4, 5, 6)),
            "all_three_driver_coordinates_bitwise_frozen")
    changed = any(value != 0 for value in displacement)
    if step > 0 and not changed:
        reason = "dyadic_proposal_rounds_to_identity"
    dot = sum((g * s for g, s in zip(gradient, displacement)), F(0))
    error_cost = sum((e * abs(s) for e, s in zip(eps, displacement)), F(0))
    quadratic_cost = curvature * sum((s * s for s in displacement), F(0)) / 2
    lower = dot - error_cost - quadratic_cost
    return {
        "old": old, "new": new, "actual_displacement": displacement,
        "active_gradient": active, "A": square, "E": error, "G": certified_linear,
        "L": curvature, "rho": radius, "lambda": step, "lambda_exponent": exponent,
        "lambda_cap": cap, "reason": reason, "actual_coordinates_changed": changed,
        "linear_term": dot, "gradient_error_term": error_cost,
        "quadratic_term": quadratic_cost, "LB": lower,
    }


def difference(after, before):
    return after.lower() - before.upper(), after.upper() - before.lower()


def transfer(proposal, old_fixed, old_optimal, new_fixed, new_selected, new_optimal):
    """Keep optimal and actually selected-policy improvements separate."""
    delta0 = max(F(0), old_optimal.upper() - old_fixed.lower())
    delta1 = max(F(0), new_optimal.upper() - new_selected.lower())
    lower = proposal["LB"]
    fixed_gain = difference(new_fixed, old_fixed)
    selected_gain = difference(new_selected, old_optimal)
    selected_vs_selected = difference(new_selected, old_fixed)
    optimal_gain = difference(new_optimal, old_optimal)
    require(old_fixed.lower() <= old_optimal.upper(), "old_policy_optimal_envelope_consistent")
    require(new_fixed.lower() <= new_optimal.upper(), "transported_policy_optimal_envelope_consistent")
    require(new_selected.lower() <= new_optimal.upper(), "new_policy_optimal_envelope_consistent")
    require(lower <= fixed_gain[1], "contradiction_fixed_policy_lower_bound")
    require(lower - delta0 <= optimal_gain[1], "contradiction_optimal_transfer_bound")
    require(lower - delta0 - delta1 <= selected_gain[1], "contradiction_selected_transfer_bound")
    require(lower - delta1 <= selected_vs_selected[1], "contradiction_actual_policy_transfer_bound")
    return {
        "delta0": delta0, "delta1": delta1, "LB_minus_delta0": lower - delta0,
        "LB_minus_delta0_minus_delta1": lower - delta0 - delta1,
        "LB_minus_delta1_relative_old_selected_policy": lower - delta1,
        "fixed_policy_independent_gain_interval": fixed_gain,
        "new_selected_minus_old_optimal_interval": selected_gain,
        "new_selected_minus_old_selected_interval": selected_vs_selected,
        "new_optimal_minus_old_optimal_interval": optimal_gain,
        "certified_selected_improvement": bool(
            proposal["actual_coordinates_changed"] and lower - delta0 - delta1 > 0),
        "independent_selected_gain_lower_positive": bool(selected_gain[0] > 0),
        "nonpositive_transfer_preserved": bool(lower - delta0 - delta1 <= 0),
    }


def json_ready(value):
    if type(value) is F:
        return exact_record(value)
    if isinstance(value, dict):
        return {str(key): json_ready(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [json_ready(item) for item in value]
    if type(value) in (str, int, bool, float) or value is None:
        if type(value) is float:
            require(math.isfinite(value), "finite_json_float")
        return value
    raise TypeError("unexpected_record_type:" + type(value).__name__)

