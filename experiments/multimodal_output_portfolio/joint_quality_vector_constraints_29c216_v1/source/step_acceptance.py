"""Exact sufficient step and interval-acceptance checks; no forward evaluation.

Directional remainder inputs are full bounds along the stated direction:
|f(theta+t*d)-f(theta)-t*Df(theta)[d]| <= B*t*t/2.
They are not unscaled Hessian constants. H50/J90 are not imported or assumed.
"""
from fractions import Fraction
from bounded_rational import Trace, Work, rational, vector, MAX_CONSTRAINTS

QUALITIES = ("H_T", "H_I", "H_A", "H_V")
DEFINITION_KEYS = (
    "objective_definition_sha256", "quality_definition_sha256",
    "utility_definition_sha256", "fee_rule_sha256",
    "exogenous_law_sha256", "input_split_sha256", "target_binding_sha256",
    "resource_contract_sha256",
)
EVALUATION_KEYS = (
    "owner_sha256", "complete_forward_sha256", "complete_outputs_sha256",
    "actual_path_resource_report_sha256", "comparison_domain_report_sha256",
    "strict_enclosure_report_sha256",
)


def robust_slopes(nominal_slopes, dual_error_bounds, metric_norm_squared,
                  norm_upper, *, retain):
    """Cauchy-Schwarz in the admitted M/M^{-1} metric, without a sqrt call."""
    trace = Trace(retain)
    trace.emit("quality_vector.slope.request", {
        "nominal_slopes": nominal_slopes, "dual_error_bounds": dual_error_bounds,
        "metric_norm_squared": metric_norm_squared, "norm_upper": norm_upper,
    })
    w = Work()
    try:
        nominal = vector(nominal_slopes)
        errors = vector(dual_error_bounds, len(nominal))
        norm2, upper = rational(metric_norm_squared), rational(norm_upper)
        if (not 5 <= len(nominal) <= 9 or norm2 < 0 or upper < 0
                or any(e < 0 for e in errors) or w.mul(upper, upper) < norm2):
            raise ValueError("Complete J/four-quality rows and proved norm upper bound")
        lower = tuple(w.sub(a, w.mul(e, upper)) for a, e in zip(nominal, errors))
        result = {
            "slope_lowers": lower, "norm_upper": upper,
            "gradient_error_truth_or_uniformity_proved_here": False,
            "scope": "conditional on each full derivative dual-norm error bound",
        }
        trace.emit("quality_vector.slope.return", result)
        return result
    except Exception as exc:
        trace.emit("quality_vector.slope.failure", {
            "type": type(exc).__name__, "message": str(exc),
        })
        raise


def _pin(value):
    if (type(value) is not str or len(value) != 64
            or any(c not in "0123456789abcdef" for c in value)):
        raise ValueError("Actual complete SHA256 binding required")
    return value


def _rows(rows):
    if type(rows) is not tuple or not 4 <= len(rows) <= MAX_CONSTRAINTS:
        raise ValueError("Four quality rows, at most eight total")
    expected = {"name", "slack_lower", "slope_lower", "directional_remainder_bound"}
    out = []
    for row in rows:
        if type(row) is not dict or set(row) != expected:
            raise ValueError("Explicit complete sufficient-bound row")
        if type(row["name"]) is not str or not 1 <= len(row["name"]) <= 48:
            raise ValueError("Bounded row name")
        s = rational(row["slack_lower"])
        a = rational(row["slope_lower"])
        b = rational(row["directional_remainder_bound"])
        if b < 0:
            raise ValueError("Nonnegative directional curvature bound")
        out.append((row["name"], s, a, b))
    names = tuple(x[0] for x in out)
    if names[:4] != QUALITIES or len(set(names)) != len(names):
        raise ValueError("All four quality floors must be included once")
    return tuple(out)


def bounded_steps(objective_slope_lower, objective_remainder_bound, rows,
                  steps, segment_upper, *, retain):
    """Inspect every predeclared step; return first sufficient positive step.

    No model call or adaptive additional step is authorized. Negative lower
    slack is allowed: in that case feasibility need not improve on shrinking.
    A failure of a sufficient bound is not actual infeasibility.
    """
    trace = Trace(retain)
    trace.emit("quality_vector.steps.request", {
        "objective_slope_lower": objective_slope_lower,
        "objective_remainder_bound": objective_remainder_bound, "rows": rows,
        "steps": steps, "segment_upper": segment_upper,
    })
    w = Work()
    try:
        a = rational(objective_slope_lower)
        b = rational(objective_remainder_bound)
        limit = rational(segment_upper)
        ts = vector(steps)
        rs = _rows(rows)
        if (b < 0 or limit < 0 or not 1 <= len(ts) <= 8
                or any(t <= 0 for t in ts)
                or any(ts[i] <= ts[i + 1] for i in range(len(ts) - 1))):
            raise ValueError("Fixed descending positive step list and segment bound")
        checked = []
        for ordinal, t in enumerate(ts):
            tt = w.mul(t, t)
            gain = w.sub(w.mul(t, a), w.div(w.mul(b, tt), Fraction(2)))
            slacks = tuple((name, w.sub(w.add(s, w.mul(t, ai)),
                             w.div(w.mul(bi, tt), Fraction(2))))
                           for name, s, ai, bi in rs)
            conditions = {
                "positive_slope": a > 0, "entire_segment_admitted": t <= limit,
                "strict_objective_gain": gain > 0,
                "all_quality_and_smooth_resource_floors": all(x >= 0 for _, x in slacks),
            }
            item = {
                "ordinal": ordinal, "step": t, "objective_gain_lower": gain,
                "constraint_slack_lowers": slacks, "conditions": conditions,
                "sufficient": all(conditions.values()),
            }
            trace.emit("quality_vector.steps.item", item)
            checked.append(item)
        selected = next((x["ordinal"] for x in checked if x["sufficient"]), None)
        result = {
            "status": "SUFFICIENT_IDEAL_REAL_STEP" if selected is not None else "HOLD_NO_SUFFICIENT_STEP",
            "selected_ordinal": selected, "checked": tuple(checked),
            "actual_rounded_or_clipped_owner_checked": False,
            "hard_codec_coverage_supplied_by_caller_not_proved_here": True,
            "arithmetic_operations": w.operations,
        }
        trace.emit("quality_vector.steps.return", result)
        return result
    except Exception as exc:
        trace.emit("quality_vector.steps.failure", {
            "type": type(exc).__name__, "message": str(exc),
            "arithmetic_operations": w.operations,
        })
        raise


def displacement_check(objective_linear_lower, objective_remainder_loss, rows,
                       binding, *, retain):
    """Check the realized owner displacement, never silently use t*d.

    Each row is (name, old_slack_lower, Df[Delta]_lower, remainder_loss).
    The caller must prove the supplied quantities for the exact stored Delta
    and the full segment, after any proposal rounding/projection.
    """
    trace = Trace(retain)
    trace.emit("quality_vector.displacement.request", {
        "objective_linear_lower": objective_linear_lower,
        "objective_remainder_loss": objective_remainder_loss,
        "rows": rows, "binding": binding,
    })
    w = Work()
    try:
        required = {"before_owner_sha256", "after_owner_sha256", "displacement_sha256",
                    "complete_segment_report_sha256", "derivative_bounds_report_sha256"}
        if type(binding) is not dict or set(binding) != required:
            raise ValueError("Complete realized-displacement/segment provenance")
        for value in binding.values():
            _pin(value)
        if binding["before_owner_sha256"] == binding["after_owner_sha256"]:
            raise ValueError("No claimed strict gain for an unchanged owner")
        a = rational(objective_linear_lower)
        loss = rational(objective_remainder_loss)
        if loss < 0:
            raise ValueError("Nonnegative objective remainder loss")
        if type(rows) is not tuple or not 4 <= len(rows) <= MAX_CONSTRAINTS:
            raise ValueError("Bounded complete quality/resource rows")
        names = tuple(row[0] for row in rows)
        if names[:4] != QUALITIES or len(set(names)) != len(names):
            raise ValueError("Ordered four quality rows and unique names")
        slacks = []
        for row in rows:
            if type(row) is not tuple or len(row) != 4:
                raise ValueError("Explicit displacement row")
            name, s, linear, remainder = row
            s, linear, remainder = rational(s), rational(linear), rational(remainder)
            if remainder < 0:
                raise ValueError("Nonnegative constraint remainder loss")
            slacks.append((name, w.sub(w.add(s, linear), remainder)))
        gain = w.sub(a, loss)
        result = {
            "sufficient": gain > 0 and all(x >= 0 for _, x in slacks),
            "objective_gain_lower": gain, "constraint_slack_lowers": tuple(slacks),
            "binding": binding,
            "scope": "conditional on admitted actual-displacement derivatives and segment bounds",
            "execution_or_automatic_adoption": False,
        }
        trace.emit("quality_vector.displacement.return", result)
        return result
    except Exception as exc:
        trace.emit("quality_vector.displacement.failure", {
            "type": type(exc).__name__, "message": str(exc),
        })
        raise


def _interval(value):
    a, b = vector(value, 2)
    if a > b:
        raise ValueError("Ordered strict reference interval")
    return a, b


def _evaluation(item):
    if type(item) is not dict:
        raise ValueError("Complete evaluation evidence object")
    for key in DEFINITION_KEYS + EVALUATION_KEYS:
        _pin(item[key])
    if (item["semantics"] != "reference_real_complete_forward"
            or item["input_role"] != "exposed_development_training"
            or item["quality_metric"] != "four_fixed_eta_gross_modal_CE"
            or item["terminal_kind"] != "actual_hard_codec_payoff"
            or item["utility_mode"] not in
                ("fixed_map_full_state_chain", "frozen_exogenous_coefficients")
            or item["complete_enclosures_independently_admitted"] is not True
            or item["all_path_resource_constraints_admitted"] is not True
            or item["common_reference_domain_admitted"] is not True):
        raise ValueError("Reference-real, training-only complete admitted semantics required")
    j = _interval(item["J"])
    h = tuple(_interval(item[name]) for name in QUALITIES)
    if any(lo < 0 or hi > 1 for lo, hi in h):
        raise ValueError("Gross modal quality CE intervals must lie in the proved [0,1] domain")
    return j, h


def accept_reference(initial, current, trial, *, retain):
    """A sufficient four-floor test, with same external definitions.

    J_trial.lo > J_current.hi and H_trial,m.lo >= H_initial,m.hi.
    Hash/booleans below are consumed evidence, not a substitute for separately
    reading and admitting the actual producer/enclosure/resource originals.
    """
    trace = Trace(retain)
    trace.emit("quality_vector.reference.request", {
        "initial": initial, "current": current, "trial": trial,
    })
    try:
        ji, hi = _evaluation(initial)
        jc, hc = _evaluation(current)
        jt, ht = _evaluation(trial)
        for key in DEFINITION_KEYS + ("utility_mode", "quality_metric", "terminal_kind", "semantics", "input_role"):
            if initial[key] != current[key] or current[key] != trial[key]:
                raise ValueError("Changed objective/input/law/utility/price definition: " + key)
        if trial["owner_sha256"] == current["owner_sha256"]:
            raise ValueError("Trial must be a distinct stored owner")
        objective = jt[0] > jc[1]
        floors = tuple(ht[i][0] >= hi[i][1] for i in range(4))
        result = {
            "status": "SUFFICIENT_REFERENCE_ACCEPTANCE" if objective and all(floors)
                      else "HOLD_REFERENCE_COMPARISON",
            "strict_J_gain": objective, "four_initial_H_floors": floors,
            "J_gain_lower": jt[0] - jc[1],
            "H_floor_margins": tuple(ht[i][0] - hi[i][1] for i in range(4)),
            "scope": "the pinned exposed training population and reference-real graph only",
            "scientific_start_or_automatic_weight_adoption": False,
            "observed_hard_payload_and_full_IEEE_equivalence_claimed": False,
        }
        trace.emit("quality_vector.reference.return", result)
        return result
    except Exception as exc:
        trace.emit("quality_vector.reference.failure", {
            "type": type(exc).__name__, "message": str(exc),
        })
        raise
