"""Independent Decimal and closed-form checks for the declared marked model.

This review checks the supplied finite mathematical model. It does not evaluate
natural-media generation, learned dynamics, GPU execution, or HIA compilation.
"""

import argparse
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from experiments.multimodal_output_portfolio.marked_event_ndu_20270101 import model as m


def decimal_action(state, action, values, step, profile):
    """Rebuild the unscaled moment equation at 80-digit Decimal precision."""
    d = Decimal.from_float
    with localcontext() as context:
        context.prec = 80
        h = d(step)
        law = [(h * d(e.rate), d(values[e.destination]) - d(e.fee))
               for e in action.events if e.rate > 0]
        law.insert(0, (1 - sum(p for p, _ in law), d(values[state])))
        mean = sum(p * x for p, x in law)
        variance = sum(p * (x - mean) ** 2 for p, x in law)
        rhs = mean - d(profile.beta) * ((1 + variance).sqrt() - 1) - h * d(action.running_cost)
        lo, hi = -d(profile.bound), Decimal(0)
        for _ in range(280):
            u = (lo + hi) / 2
            drift = d(profile.rho) * u + d(profile.curvature) * ((u.exp() + (-u).exp()) / 2).ln()
            if u + h * drift < rhs:
                lo = u
            else:
                hi = u
        return float((lo + hi) / 2)


def rejected(call):
    try:
        call()
    except (ValueError, ArithmeticError, OverflowError):
        return True
    return False


def decimal_directional_rhs(model, values, sensitivity, policy, directions):
    """Difference the original perturbed generator, independently of its derivative."""
    d = Decimal.from_float
    with localcontext() as context:
        context.prec = 80
        epsilon = Decimal('1e-20')

        def original(theta):
            state = [d(float(v)) + theta * d(float(s)) for v, s in zip(values, sensitivity)]
            result = []
            for i, selected in enumerate(policy):
                action = model.rows[i][selected]
                dc, changes = directions[i]
                score = -(d(action.running_cost) + theta * d(float(dc)))
                for event, (dq, dk) in zip(action.events, changes):
                    rate = d(event.rate) + theta * d(float(dq))
                    fee = d(event.fee) + theta * d(float(dk))
                    increment = state[event.destination] - state[i] - fee
                    score += rate * (increment - d(model.profile.beta) * increment ** 2 / 2)
                u = state[i]
                score -= d(model.profile.rho) * u + d(model.profile.curvature) * ((u.exp() + (-u).exp()) / 2).ln()
                result.append(score)
            return result

        plus, minus = original(epsilon), original(-epsilon)
        return [float((a - b) / (2 * epsilon)) for a, b in zip(plus, minus)]


def review():
    source_path = Path(m.__file__)
    source_digest = hashlib.sha256(source_path.read_bytes()).hexdigest()
    profile = m.Profile(2, 1, 0, .25)
    joint_a = m.Action("joint_a", 0, (m.Event(1, .5, 0), m.Event(2, .5, .5)))
    joint_b = m.Action("joint_b", 0, (m.Event(1, .5, .5), m.Event(2, .5, 0)))
    idle = m.Action("idle", 0, ())
    model = m.Model(profile, ((joint_a, joint_b), (idle,), (idle,)))
    values = (-1., -.25, -1.25)

    # Identical successor and fee marginals, different dependence. Both exact
    # laws have mean -1, with variances 9/16 and 1/16 respectively.
    with localcontext() as context:
        context.prec = 80
        expected = [float(Fraction(-17, 32)), float(-Decimal(3) / 8 - Decimal(17).sqrt() / 32)]
        collapsed = float(-Decimal(3) / 8 - Decimal(5).sqrt() / 16)
    actual = [m.action_value(0, a, values, 1., profile) for a in (joint_a, joint_b)]
    continuous = [m.continuous_rhs(model, values, (a, 0, 0))[0] for a in (0, 1)]
    checks = {
        "joint_a_closed_form": abs(actual[0] - expected[0]) < 3e-15,
        "joint_b_closed_form": abs(actual[1] - expected[1]) < 3e-15,
        "distinct_joint_laws_distinct_value": actual[1] - actual[0] > .02,
        "mean_fee_collapse_not_equivalent": min(abs(v - collapsed) for v in actual) > .01,
        "continuous_joint_gap": continuous[1] - continuous[0] == 1 / 16,
    }

    nonlinear = m.Profile(2, 1, .125, .25)
    nonlinear_results = []
    for h in (1., .25, .03125):
        for action in (joint_a, joint_b):
            reference = decimal_action(0, action, values, h, nonlinear)
            computed = m.action_value(0, action, values, h, nonlinear)
            error = abs(computed - reference)
            nonlinear_results.append({"action": action.name, "step": h,
                                      "decimal_reference": reference,
                                      "computed": computed, "absolute_error": error})
            checks[f"nonlinear_decimal_{action.name}_{h}"] = error < 3e-15

    # A paid event can preserve the observable state. Its cost and squared
    # cost still contribute to the generator. Here that ODE is exactly linear.
    paid = m.Action("paid_same_state", .125, (m.Event(0, .5, .25),))
    self_model = m.Model(profile, ((paid,),))
    terminal, duration = (-.375,), 1.25
    with localcontext() as context:
        context.prec = 80
        exact = float(-Decimal(65) / 256 - Decimal(31) / 256 * Decimal('-1.25').exp())
    refinements = []
    for steps in (16, 32, 64, 128):
        computed = m.solve(self_model, terminal, duration, steps)["value"][0]
        refinements.append({"steps": steps, "value": computed,
                            "absolute_error": abs(computed - exact)})
    errors = [row["absolute_error"] for row in refinements]
    checks["same_state_paid_event_convergence"] = all(b < a for a, b in zip(errors, errors[1:]))
    checks["same_state_first_order_ratio"] = all(1.8 < a / b < 2.2 for a, b in zip(errors, errors[1:]))

    # Exact dyadic derivative of the same-state closed generator, allowing
    # simultaneous cost, rate, fee and value perturbations.
    sensitivity = m.fixed_policy_sensitivity_rhs(
        self_model, terminal, (.125,), (0,), ((.03125, ((.0625, .125),)),)
    )[0]
    expected_sensitivity = float(Fraction(-489, 2048))
    checks["fixed_policy_joint_fee_sensitivity"] = sensitivity == expected_sensitivity

    nonlinear_model = m.Model(nonlinear, model.rows)
    coupled_sensitivity = (.125, -.0625, .09375)
    directions = ((.0625, ((.03125, .125), (-.015625, -.0625))), (0, ()), (0, ()))
    analytic = m.fixed_policy_sensitivity_rhs(nonlinear_model, values, coupled_sensitivity,
                                              (1, 0, 0), directions)
    independent = decimal_directional_rhs(nonlinear_model, values, coupled_sensitivity,
                                          (1, 0, 0), directions)
    checks["coupled_nonlinear_directional_sensitivity"] = max(abs(a - b) for a, b in zip(analytic, independent)) < 3e-14

    # Continuous comparison needs beta*M<=1. The implemented finite-law
    # sufficient condition is stronger and is checked separately.
    continuous_only = m.Model(m.Profile(1, 1, 0, 1),
                              ((m.Action("paid", 0, (m.Event(0, .125, .25),)),),))
    checks["continuous_model_admitted"] = m.continuous_rhs(continuous_only, (-.5,))[0] == .46484375
    checks["discrete_stronger_domain_rejected"] = rejected(lambda: continuous_only.admit_step(.25))
    checks["derived_nonfinite_profile_rejected"] = rejected(lambda: m.Profile(1e6, 1e308, 9e307, 0))
    checks["nonfinite_sensitivity_rejected"] = rejected(lambda: m.fixed_policy_sensitivity_rhs(
        self_model, terminal, (float("nan"),), (0,), ((0, ((0, 0),)),)))
    zero_rate = m.Model(profile, ((m.Action("zero_rate_large_fee", 0,
                                           (m.Event(0, 0, 1e308),)),),))
    checks["zero_rate_large_fee_continuous"] = m.continuous_rhs(zero_rate, (-1.,)) == (1.,)
    checks["zero_rate_large_fee_zero_direction"] = m.fixed_policy_sensitivity_rhs(
        zero_rate, (-1.,), (0.,), (0,), ((0, ((0, 0),)),)) == (0.,)
    checks["zero_rate_nonzero_direction_overflow_rejected"] = rejected(lambda: m.fixed_policy_sensitivity_rhs(
        zero_rate, (-1.,), (0.,), (0,), ((0, ((1, 0),)),)))
    fast_rate = m.Model(profile, ((m.Action("large_rate", 0, (m.Event(1, 1.7e308, 0),)),), (idle,)))
    checks["derived_continuous_overflow_rejected"] = rejected(lambda: m.continuous_rhs(fast_rate, (-2., 0.)))
    checks["derived_sensitivity_overflow_rejected"] = rejected(lambda: m.fixed_policy_sensitivity_rhs(
        self_model, terminal, (1e308,), (0,), ((1e308, ((0, 0),)),)))
    checks["boolean_value_rejected"] = rejected(lambda: m.continuous_rhs(self_model, (False,)))
    checks["outside_box_value_rejected"] = rejected(lambda: m.continuous_rhs(self_model, (-3.,)))
    checks["source_stable_during_review"] = source_digest == hashlib.sha256(source_path.read_bytes()).hexdigest()
    return {
        "schema": "hepta.marked-event-ndu.independent-review.v1",
        "model_source_sha256": source_digest,
        "review_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "reference": "80-digit Decimal roots and exact dyadic/closed-form expectations",
        "execution": "local CPU Python standard library",
        "scope": "declared finite model; not learned or natural-media quality",
        "checks": checks, "passed": all(checks.values()),
        "same_marginals_joint_laws": {"computed": actual, "closed_form_expected": expected,
                                     "mean_fee_collapsed_value": collapsed, "continuous_rhs": continuous},
        "nonlinear_decimal_roots": nonlinear_results,
        "same_state_paid_event": {"exact_continuous_value": exact, "refinements": refinements},
        "sensitivity": {"actual": sensitivity, "expected": expected_sensitivity},
        "coupled_directional_sensitivity": {"actual": analytic, "decimal_difference": independent},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = review()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(result["checks"]),
                      "failed": [name for name, passed in result["checks"].items() if not passed]}))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
