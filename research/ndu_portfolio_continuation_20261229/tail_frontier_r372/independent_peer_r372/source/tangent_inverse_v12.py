"""SOURCE_ONLY: tangent upper bound; requires the exact frozen v1.1 dependency."""
from budget_envelope import continue_value_box, h_profile_box, pair


def _tighten(argument, original):
    argument = pair(argument)
    a, b = original["slope"]
    tangent = (a + b) / 2
    if tangent <= 0:
        raise ArithmeticError("parent strict profile invariant")
    value = (original["value"][0], argument[1] / tangent)
    if value[0] > value[1] or value[1] > original["value"][1]:
        raise ArithmeticError("tangent containment invariant")
    answer = dict(original)
    answer["prior_global_slope_value"] = original["value"]
    answer["value"] = value
    answer["tangent_slope"] = tangent
    answer["strict_upper_improvement"] = value[1] < original["value"][1]
    answer["bound_kind"] = "real_logcosh_tangent_upper_v12"
    return answer


def h_profile_tangent_box(argument, rho_pref, lam, h_delta):
    argument = pair(argument)
    original = h_profile_box(argument, rho_pref, lam, h_delta)
    return _tighten(argument, original)


def continue_value_tangent_box(risk_interval, cost_interval, rho_pref, lam, h_delta):
    original = continue_value_box(risk_interval, cost_interval, rho_pref, lam, h_delta)
    return _tighten(original["outer_argument"], original)
