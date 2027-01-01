"""Unexecuted arithmetic reference for conditional full-return NDU bounds.

Definitions only: no CLI, imports, I/O, SDK, native target or adoption hook.
Real payoff bounds and simultaneous statistical validity are external premises.
Python integers do not qualify a machine implementation.
"""

U64_MAX = (1 << 64) - 1
WIDE_BITS = 512
SCHEMA = "hepta.ndu-l2.rational-arithmetic-input.v1"


class InputRejected(ValueError):
    pass


def _require(condition, code):
    if not condition:
        raise InputRejected(code)


def _rat(value, field, *, signed=False, positive=False):
    _require(type(value) is dict and set(value) == {"n", "d"},
             field + ":EXACT_RATIONAL_FIELDS")
    n, d = value["n"], value["d"]
    _require(type(n) is int and type(d) is int, field + ":INT_NOT_BOOL")
    _require(abs(n) <= U64_MAX and 1 <= d <= U64_MAX,
             field + ":U64_COMPONENT_RANGE")
    _require(signed or n >= 0, field + ":NONNEGATIVE_REQUIRED")
    _require(not positive or n > 0, field + ":POSITIVE_REQUIRED")
    return n, d


def _wide(value):
    _require(type(value) is int and abs(value).bit_length() <= WIDE_BITS,
             "CHECKED_SIGNED_MAGNITUDE_WIDTH")
    return value


def _mul(*values):
    result = 1
    for value in values:
        result = _wide(result * value)
    return result


def _add(*values):
    result = 0
    for value in values:
        result = _wide(result + value)
    return result


def _ratio_out(numerator, denominator):
    _require(denominator > 0, "POSITIVE_OUTPUT_DENOMINATOR")
    return {"numerator_hex": hex(_wide(numerator)),
            "denominator_hex": hex(_wide(denominator)), "reduced": False}


def evaluate_conditional_bound(request):
    """Check a rational kappa upper bound and a conditional gain lower bound.

    No input field can authorize adoption. Unknown fields are rejected.
    Every output states actual-task coverage is absent.
    Local mode assumes one variance cap for all four true/proxy laws.
    """
    common = {"schema", "mode", "beta", "delta", "kappa_upper",
              "reported_gain", "epsilon_parent", "epsilon_child",
              "eta_parent", "eta_child", "required_margin"}
    _require(type(request) is dict, "EXACT_REQUEST_DICT")
    _require(type(request.get("schema")) is str and request["schema"] == SCHEMA,
             "EXACT_SCHEMA")
    mode = request.get("mode")
    _require(type(mode) is str and mode in ("global", "common_variance_cap"),
             "EXACT_MODE")
    required = common | ({"variance_cap"} if mode == "common_variance_cap" else set())
    _require(set(request) == required, "EXACT_REQUEST_FIELDS")
    b, c = _rat(request["beta"], "beta")
    d, e = _rat(request["delta"], "delta", positive=True)
    k, ell = _rat(request["kappa_upper"], "kappa_upper", positive=True)

    if mode == "global":
        # (k/ell)^2 >= 1 + (b/c)^2*(d/e).
        left = _mul(k, k, c, c, e)
        right = _mul(ell, ell, _add(_mul(c, c, e), _mul(b, b, d)))
        variance_scope = "NO_VARIANCE_CAP_REQUIRED"
    else:
        v, w = _rat(request["variance_cap"], "variance_cap")
        # kappa_V^2 = 1 + b^2*v*d / (c^2*(d*w+v*e)).
        scale = _add(_mul(d, w), _mul(v, e))
        left = _mul(k, k, c, c, scale)
        right = _mul(ell, ell, _add(_mul(c, c, scale), _mul(b, b, v, d)))
        variance_scope = "ALL_FOUR_TRUE_AND_PROXY_LAWS_REQUIRE_THIS_CAP"
    _require(left >= right, "KAPPA_UPPER_BOUND_REJECTED")

    a, gden = _rat(request["reported_gain"], "reported_gain", signed=True)
    e0, f0 = _rat(request["epsilon_parent"], "epsilon_parent")
    e1, f1 = _rat(request["epsilon_child"], "epsilon_child")
    t0, u0 = _rat(request["eta_parent"], "eta_parent")
    t1, u1 = _rat(request["eta_child"], "eta_child")
    m, mden = _rat(request["required_margin"], "required_margin")

    # Literal common denominators; no floating-point, division or root.
    lower_den = _mul(gden, ell, f0, f1, u0, u1)
    lower_num = _add(
        _mul(a, ell, f0, f1, u0, u1),
        -_mul(k, e0, gden, f1, u0, u1),
        -_mul(k, e1, gden, f0, u0, u1),
        -_mul(t0, gden, ell, f0, f1, u1),
        -_mul(t1, gden, ell, f0, f1, u0))
    margin_den = _mul(lower_den, mden)
    margin_num = _add(_mul(lower_num, mden), -_mul(m, lower_den))

    return {
        "schema": "hepta.ndu-l2.rational-arithmetic-result.v1",
        "arithmetic_status": "CONDITIONAL_LOWER_BOUND_COMPUTED",
        "kappa_cross_multiply": {"left_hex": hex(left), "right_hex": hex(right),
                                  "upper_bound_valid": True},
        "conditional_true_gain_lower_bound": _ratio_out(lower_num, lower_den),
        "lower_bound_minus_required_margin": _ratio_out(margin_num, margin_den),
        "strict_margin_positive": margin_num > 0,
        "variance_premise_scope": variance_scope,
        "external_payoff_error_bounds_established_here": False,
        "external_numerical_or_statistical_bounds_established_here": False,
        "adaptive_joint_validity_established_here": False,
        "actual_task_covered": False,
        "decision_authority": "NONE",
        "production_adoption_admitted": False,
        "existing_always_restore_policy_changed": False,
    }
