"""Explicit outward dyadic projections; every input is already retained.

No empirical clipping, transcendental evaluation or automatic precision change.
The original returned rational values and each projection error remain visible.
"""
from fractions import Fraction as F
from fh_profile import ROUND_BITS, OPTIMAL_BOX, ALL_POLICY_BOX, bit_size

SCALE = 1 << ROUND_BITS


def floor_dyadic(value):
    if type(value) is not F:
        raise TypeError("Exact rational enclosure endpoint")
    return F((value.numerator * SCALE) // value.denominator, SCALE)


def ceil_dyadic(value):
    if type(value) is not F:
        raise TypeError("Exact rational enclosure endpoint")
    return F(-((-value.numerator * SCALE) // value.denominator), SCALE)


def round_local(solved, solve_return):
    raw = solved["exact_jump_control_optimum_bounds"]
    lower = solved["recommended_exact_control_lower"]
    if not 0 <= raw[0] <= raw[1] or not 0 <= lower <= raw[1]:
        raise ValueError("Original global bound and associated feasible witness required")
    interval = (floor_dyadic(raw[0]), ceil_dyadic(raw[1]))
    chosen = floor_dyadic(lower)
    if interval[0] > raw[0] or interval[1] < raw[1] or chosen > lower:
        raise ArithmeticError("Outward objective rounding")
    return {"schema": "ndu.absorbing-poisson.rounded-local.v1", "solve_return": solve_return,
        "raw_objective_bounds": raw, "raw_feasible_lower": lower,
        "objective_bounds": interval, "feasible_objective_lower": chosen,
        "endpoint_expansion": (raw[0] - interval[0], interval[1] - raw[1]),
        "feasible_lower_loss": lower - chosen, "bits": ROUND_BITS,
        "raw_gap_upper": solved["recommended_exact_control_gap_upper"],
        "rounded_gap_upper": interval[1] - chosen,
        "recommended_rates": solved["recommended_rates"],
        "rounding_after_complete_original_return": True}


def meet_h(contract, original_h, original_return):
    if contract["optimal"]["box"] != OPTIMAL_BOX or contract["all_policy"]["box"] != ALL_POLICY_BOX:
        raise ValueError("Fixed independently admitted expanded contract")
    value = original_h["at"]
    if not OPTIMAL_BOX[0] <= value <= OPTIMAL_BOX[1]:
        raise ValueError("Only optimal-domain oracle points in this execution")
    speed = contract["optimal"]["M_H"]
    raw = original_h["H_bounds"]
    actual = (max(-speed, raw[0]), min(speed, raw[1]))
    if actual[0] > actual[1]:
        raise ValueError("Empty H intersection with proved analytic domain")
    result = dict(original_h)
    result.update(H_bounds=actual, original_composed_h_return=original_return,
        original_H_bounds=raw, proved_analytic_range=(-speed, speed),
        analytic_intersection_not_an_empirical_clip=True)
    return result


def round_euler(contract, returned, original_return):
    raw = returned["next"]
    if returned["proved_invariant_box"] != OPTIMAL_BOX or contract["optimal"]["box"] != OPTIMAL_BOX:
        raise ValueError("Fixed optimal invariant box binding")
    outward = (floor_dyadic(raw[0]), ceil_dyadic(raw[1]))
    actual = (max(OPTIMAL_BOX[0], outward[0]), min(OPTIMAL_BOX[1], outward[1]))
    if actual[0] > actual[1] or actual[0] > raw[0] or actual[1] < raw[1]:
        raise ValueError("Empty or inward time-step enclosure")
    expansion = (raw[0] - actual[0]) + (actual[1] - raw[1])
    if not 0 <= expansion <= F(2, SCALE):
        raise ArithmeticError("Exact outward time-step expansion")
    return {"schema": "ndu.absorbing-poisson.rounded-euler.v1",
        "original_euler_return": original_return, "raw_next_before_dyadic_rounding": raw,
        "outward_next_before_proved_box_intersection": outward, "next": actual,
        "proved_invariant_box": OPTIMAL_BOX, "bits": ROUND_BITS,
        "endpoint_expansion": (raw[0] - actual[0], actual[1] - raw[1]),
        "width_upper_including_rounding": returned["width_upper"] + expansion,
        "local_flow_remainder": returned["local_flow_remainder"],
        "no_empirical_clipping_or_new_oracle_calls": True}


def round_loss(returned, original_return):
    raw = returned["next_loss_upper"]
    if type(raw) is not F or raw < 0 or returned["mode"] != "dissipative":
        raise ValueError("Predeclared nonnegative dissipative policy loss bound")
    actual = ceil_dyadic(raw)
    if not 0 <= actual - raw < F(1, SCALE):
        raise ArithmeticError("Outward held-policy loss rounding")
    return {"schema": "ndu.absorbing-poisson.rounded-held-loss.v1",
        "original_loss_return": original_return, "raw_loss_upper": raw,
        "next_loss_upper": actual, "rounding_added": actual - raw, "bits": ROUND_BITS,
        "next_cell_consumes_this_rounded_upper": True}


def final_policy_interval(contract, optimum, loss, step_returns):
    if contract["optimal"]["box"] != OPTIMAL_BOX or contract["all_policy"]["box"] != ALL_POLICY_BOX:
        raise ValueError("Fixed proved optimal and common-policy domain required")
    if type(optimum) is not tuple or len(optimum) != 2 or type(loss) is not F or loss < 0:
        raise TypeError("Complete final optimal enclosure and policy loss")
    if not OPTIMAL_BOX[0] <= optimum[0] <= optimum[1] <= OPTIMAL_BOX[1]:
        raise ValueError("Final optimal interval not in fixed invariant box")
    raw = (optimum[0] - loss, optimum[1])
    actual = (max(ALL_POLICY_BOX[0], raw[0]), min(ALL_POLICY_BOX[1], raw[1]))
    if actual[0] > actual[1]:
        raise ValueError("Empty final real-policy value intersection")
    if any(bit_size(x) > 4096 for x in (*optimum, loss, *raw, *actual)):
        raise ValueError("Unchanged bounded Fraction formula input domain")
    return {"schema": "ndu.absorbing-poisson.real-held-policy-value.v1",
        "optimal_value_interval": optimum, "optimal_minus_held_policy_upper": loss,
        "raw_held_policy_interval": raw, "held_policy_interval": actual,
        "proved_all_policy_box": ALL_POLICY_BOX, "original_step_returns": step_returns,
        "derivation": "U-W in [0,D], U in optimum; then intersect independently proved common box",
        "policy_ODE_not_separately_numerically_solved": True,
        "no_policy_or_step_can_be_changed_after_this_certificate": True}
