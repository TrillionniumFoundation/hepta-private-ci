"""Exact-rational budget planning for an explicit mean approximation to CE.

This planner evaluates no reward, CE, gradient or RNG. Error and moment bounds
are externally declared assumptions, not established by the budget arithmetic.
Positive eta is never relabeled zero. Decimal formatting is display-only.
"""
from decimal import Decimal, localcontext
from fractions import Fraction


def _exact(value, name):
    if type(value) in (bool, float):
        raise TypeError(name + " requires an exact integer, string, Decimal or Fraction")
    if not isinstance(value, (str, int, Decimal, Fraction)):
        raise TypeError(name + " has no supported exact representation")
    if isinstance(value, Decimal) and not value.is_finite():
        raise ValueError(name + " must be finite")
    try:
        return Fraction(value)
    except (ValueError, ZeroDivisionError) as error:
        raise ValueError(name + " must be a finite rational value") from error


def _nonnegative(value, name):
    result = _exact(value, name)
    if result < 0:
        raise ValueError(name + " must be nonnegative")
    return result


def _shown(value):
    if value is None:
        return None
    with localcontext() as context:
        context.prec = 60
        display = format(Decimal(value.numerator) / Decimal(value.denominator), ".18E")
    return {"fraction": str(value), "decimal_display_rounded": display}


def _gradient_plan(eta, width, specification):
    if specification is None:
        return {"status": "not_requested", "admissible": None}
    allowed = {"tolerance", "sampling_error", "machine_error", "path_l2",
               "joint_score_l2", "regularity_declared"}
    if not isinstance(specification, dict) or set(specification) - allowed:
        raise ValueError("gradient must be a dictionary with the declared fields")
    if "tolerance" not in specification:
        raise ValueError("gradient tolerance is required when a gradient is requested")
    tolerance = _nonnegative(specification["tolerance"], "gradient tolerance")
    values = {}
    for key in ("sampling_error", "machine_error", "path_l2", "joint_score_l2"):
        item = specification.get(key)
        values[key] = None if item is None else _nonnegative(item, "gradient " + key)
    regularity = specification.get("regularity_declared", False)
    if type(regularity) is not bool:
        raise TypeError("regularity_declared must be a boolean")
    t = eta * width
    bias, missing = None, []
    if eta == 0:
        bias, method = Fraction(0), "exact_eta_zero_identity"
    elif not regularity:
        method = "unavailable"
        missing.append("regularity_contract")
    elif values["path_l2"] is None or values["joint_score_l2"] is None:
        method = "unavailable"
        missing += [key for key in ("path_l2", "joint_score_l2") if values[key] is None]
    elif t >= 1:
        method = "unavailable"
        missing.append("rational_envelope_requires_eta_times_width_less_than_one")
    else:
        moment = values["path_l2"] + width * values["joint_score_l2"]
        bias = t * moment / (2 * (1 - t))
        method = "expm1_majorant_t_over_one_minus_t"
    missing += [key for key in ("sampling_error", "machine_error") if values[key] is None]
    total = None if missing else bias + values["sampling_error"] + values["machine_error"]
    fit = None if total is None else total <= tolerance
    return {
        "status": "uncertified" if fit is None else (
            "within_declared_budget" if fit else "outside_declared_budget"),
        "admissible": fit, "norm": "Euclidean parameter-gradient norm",
        "tolerance": _shown(tolerance), "bias_bound": _shown(bias),
        "bias_method": method, "eta_times_width": _shown(t),
        "sampling_error": _shown(values["sampling_error"]),
        "machine_error": _shown(values["machine_error"]),
        "path_l2": _shown(values["path_l2"]), "joint_score_l2": _shown(values["joint_score_l2"]),
        "regularity_declared": regularity, "missing_contract": missing,
        "total_error_bound": _shown(total),
        "remaining_budget": _shown(None if total is None else tolerance - total),
    }


def plan_mean_surrogate(eta, bounds, value_tolerance, *, sampling_error, machine_error,
                        gradient=None, mean_suboptimality_bound=None):
    """Plan a mean surrogate without dropping the requested nonzero risk.

    For R in fixed [a,b], 0 <= E R - CE_eta(R) <= eta*(b-a)^2/8.
    Compare this bias plus externally declared mean sampling/arithmetic errors
    with value_tolerance. The decision is exact Fraction arithmetic.

    Optional gradient fields: tolerance, sampling_error, machine_error, path_l2,
    joint_score_l2 and regularity_declared. For eta>0, the latter asserts fixed
    common coordinates, E score=0, valid interchange of derivative/expectation,
    and parameter-independent eta/bounds. With t=eta*(b-a)<1, the safe bias is
    t*(D2+(b-a)*S2)/(2*(1-t)), where D2 and S2 are externally bounded L2 norms.
    Exact eta=0 has zero bias without needing D2/S2; its sampling/arithmetic
    gradient errors still require separate bounds.

    mean_suboptimality_bound is an independent bound on E R_opt-E R_selected
    over the declared policy class. It is not inferred from pointwise sample
    errors here. Its one-sided CE regret bound is mean_gap + eta*(b-a)^2/8.
    """
    eta = _nonnegative(eta, "eta")
    if not isinstance(bounds, (tuple, list)) or len(bounds) != 2:
        raise ValueError("bounds must be a pair of exact finite endpoints")
    lower, upper = (_exact(value, "bound") for value in bounds)
    if lower > upper:
        raise ValueError("bounds are reversed")
    tolerance = _nonnegative(value_tolerance, "value tolerance")
    sampling = _nonnegative(sampling_error, "sampling error")
    arithmetic = _nonnegative(machine_error, "machine error")
    width = upper - lower
    bias = eta * width * width / 8
    total = bias + sampling + arithmetic
    fit = total <= tolerance
    regret = None
    if mean_suboptimality_bound is not None:
        mean_gap = _nonnegative(mean_suboptimality_bound, "mean suboptimality bound")
        regret = {
            "mean_suboptimality_bound": _shown(mean_gap),
            "ce_regret_bound": _shown(mean_gap + bias),
            "requires_common_policy_class_and_external_mean_gap_bound": True,
            "pointwise_sampling_errors_were_not_promoted_to_uniform_policy_bounds": True,
        }
    return {
        "schema": "hepta-explicit-mean-surrogate-budget-v1",
        "scope": "conditional budget check, not validation of supplied bounds",
        "target_eta": _shown(eta), "target_eta_is_exactly_zero": eta == 0,
        "bounds": [_shown(lower), _shown(upper)], "width": _shown(width),
        "value": {
            "status": "mean_value_admissible" if fit else "mean_value_not_admissible",
            "admissible": fit, "tolerance": _shown(tolerance),
            "one_sided_risk_bias_bound": _shown(bias),
            "sampling_error_bound": _shown(sampling), "machine_error_bound": _shown(arithmetic),
            "total_error_bound": _shown(total), "remaining_budget": _shown(tolerance - total),
            "failure_action": None if fit else (
                "Evaluate the declared CE with separately controlled precision/error, "
                "or reduce the sampling/machine error bounds; preserve the exact eta."),
        },
        "gradient": _gradient_plan(eta, width, gradient),
        "policy_regret": regret,
        "bounds_verified_by_planner": False,
        "training_or_policy_improvement_guaranteed": False,
    }
