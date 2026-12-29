"""Conditional exact error algebra: no solver, exp/log, model or data access.

Bounds must be authenticated outside this module. Empirical floating residuals
are not accepted as automatically proving a machine/real discrepancy bound.
"""
from fractions import Fraction

INPUT_BITS = 128
RESULT_BITS = 4096
MAX_ACTIONS = 16


def _q(x):
    if type(x) is not Fraction or x < 0:
        raise ValueError("nonnegative exact Fraction required")
    if max(x.numerator.bit_length(), x.denominator.bit_length()) > INPUT_BITS:
        raise ValueError("input bit cap")
    return x


def _return(retain, name, value):
    retain({"name": name, "value": value})
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > RESULT_BITS:
        raise ValueError("result bit cap after complete return")
    return value


def c0_error_bound(*, h, rho_lower, a_upper, child_box_width, root_abs_bound,
                   child_error, probability_error, rho_error, cubic_error,
                   a_error, solve_error, fee_error, retain):
    """One common-clock C0 action, including its outside fee.

    h=1 uses the old driver. Other h is the separate saturated-clock profile.
    Common lawful domain and nonnegative cubic are external premises.
    """
    for x in (h, rho_lower, a_upper, child_box_width, root_abs_bound,
              child_error, probability_error, rho_error, cubic_error,
              a_error, solve_error, fee_error):
        _q(x)
    if h <= 0 or probability_error > 1:
        raise ValueError("clock/probability domain")
    if 2 * a_upper * child_box_width >= 1:
        raise ValueError("common monotonicity domain not admitted")
    if not callable(retain):
        raise ValueError("retainer required")
    contraction = _return(retain, "contraction", 1 / (1 + h * rho_lower))
    local = _return(
        retain, "local_inside_error",
        (child_box_width + a_upper * child_box_width ** 2) * probability_error
        + h * (root_abs_bound * rho_error
               + root_abs_bound ** 3 * cubic_error + a_error))
    value = _return(retain, "action_error",
                    contraction * (child_error + local) + solve_error + fee_error)
    return {"action_error": value, "contraction": contraction,
            "status": "conditional_real_bound_not_machine_certificate"}


def node_error_bound(*, emit_error, continuation_errors, actor_error_bound, retain):
    """actor_error_bound already encloses the real log/exp TV expression."""
    _q(emit_error)
    _q(actor_error_bound)
    if type(continuation_errors) is not tuple or len(continuation_errors) > MAX_ACTIONS:
        raise ValueError("bounded action tuple required")
    for value in continuation_errors:
        _q(value)
    if not callable(retain):
        raise ValueError("retainer required")
    value = max((emit_error,) + continuation_errors) + actor_error_bound
    return _return(retain, "node_error", value)
