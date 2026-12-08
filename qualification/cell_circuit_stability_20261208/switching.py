"""Conditional common-norm certificates and moving-fixed-point error bounds."""

from fractions import Fraction
import hashlib
import json
from pathlib import Path

from stability import check_gain, matvec, rational, weighted_norm

PLAN_SHA256 = "8824b7a951a0ee8fbeacac9a413d364bbe82559735d7f63c2fd84052a7584775"


def check_switching_family(matrices, weights, kappa):
    """Check supplied gains with one norm; do not certify arbitrary switching."""
    matrices = tuple(matrices)
    weights = tuple(weights)
    if not matrices:
        raise ValueError("a nonempty matrix family is required")
    checks = [check_gain(matrix, weights, kappa) for matrix in matrices]
    return {
        "scope": "supplied_family_common_gain_inequality_only",
        "passed": all(item["passed"] for item in checks),
        "members": checks,
        "not_checked": ["actual_component_gains", "common_complete_invariant_domain",
                        "state_migrations", "asynchronous_events", "nonlinear_routing"],
    }


def tracking_envelope(initial_error, kappas, fixed_point_drifts):
    """Evaluate e[t+1] <= kappa[t]*e[t] + drift[t] exactly, under its hypotheses."""
    error = rational(initial_error)
    gains = tuple(map(rational, kappas))
    drifts = tuple(map(rational, fixed_point_drifts))
    if error < 0 or len(gains) != len(drifts):
        raise ValueError("nonnegative initial error and matching sequences required")
    if any(not 0 <= gain < 1 for gain in gains) or any(drift < 0 for drift in drifts):
        raise ValueError("contractive gains and nonnegative drifts required")
    bounds = [error]
    for gain, drift in zip(gains, drifts):
        error = gain * error + drift
        bounds.append(error)
    return tuple(bounds)


def _record(vector):
    return [str(value) for value in vector]


def experiment():
    raw_plan = Path(__file__).with_name("switching_plan.json").read_bytes()
    if hashlib.sha256(raw_plan).hexdigest() != PLAN_SHA256:
        raise ValueError("this frozen study requires its exact reviewed plan")
    plan = json.loads(raw_plan)
    negative = plan["negative"]
    matrices = negative["matrices"]
    checks = [check_gain(a, v, negative["individual_kappa"])
              for a, v in zip(matrices, negative["individual_weights"])]
    x = tuple(map(rational, negative["initial"]))
    trajectory = [_record(x)]
    for _ in range(negative["alternating_pairs"]):
        for matrix in matrices:
            x = matvec(matrix, x)
            trajectory.append(_record(x))
    pair = [["1/4", "1"], ["1", "17/4"]]
    # P*1 >= (5/4)*1 and P >= 0 prove exponential growth at pair boundaries.
    lower = Fraction(5, 4) ** negative["alternating_pairs"]
    negative_result = {
        "individual_certificates": checks,
        "cross_certificates": [check_switching_family(matrices, v, "3/4")
                               for v in negative["individual_weights"]],
        "two_step_matrix": pair,
        "two_step_at_ones": _record(matvec(pair, (1, 1))),
        "trajectory": trajectory,
        "coordinate_lower_bound_at_final_pair": str(lower),
        "observed_growth_bound_holds": min(x) >= lower,
        "no_common_kappa_below_one_proof": "Requires 4 <= (kappa-1/2)^2 with kappa >= 1/2; impossible for kappa < 1.",
    }

    positive = plan["positive"]
    weights = positive["common_weights"]
    kappa = rational(positive["common_kappa"])
    events = positive["events"]
    x = tuple(map(rational, positive["initial"]))
    bounds = tracking_envelope(0, [kappa] * events, [Fraction(1, 16)] * events)
    errors = [weighted_norm(x, weights)]
    for t in range(events):
        target = (Fraction(t, 8), Fraction(t, 16))
        shifted = tuple(value - p for value, p in zip(x, target))
        product = matvec(positive["matrices"][t % 2], shifted)
        x = tuple(value + p for value, p in zip(product, target))
        next_target = (Fraction(t + 1, 8), Fraction(t + 1, 16))
        errors.append(weighted_norm(tuple(a - b for a, b in zip(x, next_target)), weights))
    positive_result = {
        "certificate": check_switching_family(positive["matrices"], weights, kappa),
        "errors": _record(errors),
        "envelope": _record(bounds),
        "all_bounds_hold": all(error <= bound for error, bound in zip(errors, bounds)),
        "limsup_upper_bound": "1/4",
    }

    events = plan["sharp_scalar"]["events"]
    x = Fraction(0)
    scalar_bounds = tracking_envelope(0, [Fraction(3, 4)] * events,
                                     [Fraction(1, 8)] * events)
    scalar_errors = [Fraction(0)]
    for t in range(events):
        x = Fraction(3, 4) * x + Fraction(t, 32)
        scalar_errors.append(abs(x - Fraction(t + 1, 8)))
    scalar_result = {
        "errors": _record(scalar_errors),
        "envelope": _record(scalar_bounds),
        "all_bounds_equal": scalar_errors == list(scalar_bounds),
        "limiting_tracking_error": "1/2",
        "scope": "exact finite equality plus closed-form limit, not a task benefit",
    }
    events = plan["nonuniform_contraction"]["events"]
    x = Fraction(1)
    nonuniform = []
    for t in range(events):
        gain = 1 - Fraction(1, (t + 2) ** 2)
        x *= gain
        nonuniform.append({"gain": str(gain), "state": str(x)})
    expected = Fraction(events + 2, 2 * (events + 1))
    return {"plan": plan, "negative_switching": negative_result,
            "common_norm_tracking": positive_result, "sharp_scalar_tracking": scalar_result,
            "nonuniform_contraction": {"trajectory": nonuniform,
                                       "closed_form_final": str(expected),
                                       "final_equals_closed_form": x == expected,
                                       "nonzero_limit": "1/2"}}


if __name__ == "__main__":
    print(json.dumps(experiment(), indent=2))
