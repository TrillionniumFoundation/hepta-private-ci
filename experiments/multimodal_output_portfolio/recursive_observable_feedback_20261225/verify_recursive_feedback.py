"""Independent full-policy enumeration and closed-form non-entropic checks."""
from decimal import Decimal, localcontext
from fractions import Fraction
import json
from pathlib import Path
import time

import recursive_feedback as r


def timing_checks():
    a = r.information_timing(2, 2)
    b = r.information_timing(Fraction(1, 2), Fraction(1, 2))
    c = r.information_timing(2, Fraction(1, 2))
    # Independent radical/rational formula; no recursive evaluator is used here.
    low = Decimal(7)/10+Decimal(3)/(2*Decimal(5).sqrt())
    high = Decimal(8)/5
    assert abs(a["early_inner"]-high) < Decimal("1e-60")
    assert abs(a["late_inner"]-low) < Decimal("1e-60")
    assert abs(b["early_inner"]-low) < Decimal("1e-60")
    assert abs(b["late_inner"]-high) < Decimal("1e-60")
    assert abs(c["early_inner"]-Decimal(9)/7) < Decimal("1e-60")
    assert abs(c["late_inner"]-Decimal(9)/7) < Decimal("1e-60")
    assert abs(c["early_root"]-Decimal(9)/8) < Decimal("1e-60")
    assert a["early_root"] > a["late_root"]
    assert b["early_root"] < b["late_root"]
    # Deterministic continuation removes gamma, but psi still changes substitution.
    for gamma in (Fraction(1, 2), Fraction(1), Fraction(2), Fraction(3)):
        assert abs(r.risk_mean((9,), (Fraction(1),), gamma)-9) < Decimal("1e-60")
    assert abs(r.temporal_aggregate(1, 9, 2)-4) < Decimal("1e-60")
    assert abs(r.temporal_aggregate(1, 9, Fraction(1, 2))-Decimal(9)/5) < Decimal("1e-60")
    return {"early_preferred": {k: str(v) for k, v in a.items()},
            "late_preferred": {k: str(v) for k, v in b.items()},
            "expected_utility_alignment": {k: str(v) for k, v in c.items()}}


def derivative_checks():
    h = Decimal("1e-16")
    probabilities = (Fraction(1, 3), Fraction(2, 3))
    values = (Decimal("1.3"), Decimal("4.2"))
    error, count = Decimal(0), 0
    for gamma in (Decimal("0.5"), Decimal(1), Decimal(2)):
        risk = r.risk_mean(values, probabilities, gamma)
        for i in range(2):
            plus, minus = list(values), list(values)
            plus[i] += h
            minus[i] -= h
            finite = (r.risk_mean(plus, probabilities, gamma)
                      -r.risk_mean(minus, probabilities, gamma))/(2*h)
            analytic = r.dec(probabilities[i])*(gamma*(risk/values[i]).ln()).exp()
            error = max(error, abs(finite-analytic))
            assert analytic > 0 and abs(finite-analytic) < Decimal("1e-29")
            count += 1
        for psi in (Decimal("0.5"), Decimal(1), Decimal(2)):
            flow = Decimal("0.9")
            value = r.temporal_aggregate(flow, risk, psi)
            analytic = Decimal("0.5")*((value/risk).ln()/psi).exp()
            finite = (r.temporal_aggregate(flow, risk+h, psi)
                      -r.temporal_aggregate(flow, risk-h, psi))/(2*h)
            error = max(error, abs(finite-analytic))
            assert analytic > 0 and abs(finite-analytic) < Decimal("1e-29")
            count += 1
    return {"comparisons": count, "maximum_absolute_error": str(error),
            "central_difference_step": str(h)}


def exhaustive_policies():
    cases, total_plans, maximum_error = [], 0, Decimal(0)
    for prior in (Fraction(1, 5), Fraction(1, 2), Fraction(4, 5)):
        for accuracy in (Fraction(1, 2), Fraction(4, 5), Fraction(1)):
            for preference in (Fraction(0), Fraction(1, 2), Fraction(1)):
                for budget in (1, 2, 3):
                    for endogenous in (False, True):
                        value, plan = r.solve(prior, preference, budget, accuracy, endogenous)
                        all_values = [r.evaluate_plan_independently(p, prior, preference,
                                                                  accuracy, endogenous)
                                      for p in r.all_plans(budget)]
                        independent = max(all_values)
                        error = abs(independent-value)
                        maximum_error = max(maximum_error, error)
                        assert error < Decimal("1e-55")
                        replay = r.evaluate_plan_independently(plan, prior, preference,
                                                             accuracy, endogenous)
                        assert abs(replay-value) < Decimal("1e-55")
                        statistics = r.physical_statistics(plan, prior, accuracy)
                        assert Fraction(statistics["mean_physical_units"]) <= budget
                        total_plans += len(all_values)
                        cases.append({"prior_one": str(prior), "signal_accuracy": str(accuracy),
                                      "preference": str(preference), "budget": budget,
                                      "endogenous_preference": endogenous,
                                      "bellman_value": str(value), "plan": plan,
                                      "independent_policy_count": len(all_values),
                                      "independent_value_error": str(error), **statistics})
    # No signal means no target information, including at point-mass priors.
    for prior in (Fraction(0), Fraction(1, 5), Fraction(1, 2), Fraction(1)):
        for _, _, posterior in r.observation_branches(prior, Fraction(1, 2)):
            assert posterior == prior
    informative, plan = r.solve(Fraction(1, 2), 1, 2, Fraction(4, 5), False)
    assert informative > Decimal("1.8") and plan[0] == "query"
    assert r.physical_statistics(plan, Fraction(1, 2), Fraction(4, 5))["outcome_correct_probability"] == "4/5"
    for endogenous in (False, True):
        value, plan = r.solve(Fraction(1, 2), 1, 2, Fraction(1, 2), endogenous)
        assert abs(value-Decimal("1.8")) < Decimal("1e-55") and plan[0] == "stop"
    return {"configurations": len(cases), "independent_policies_evaluated": total_plans,
            "maximum_bellman_vs_enumeration_error": str(maximum_error), "cases": cases}


def reject_checks():
    rejected = 0
    for call in (
        lambda: r.power_mean((1, 2), (Fraction(1, 2),), 1),
        lambda: r.power_mean((1, 2), (Fraction(1), Fraction(1)), 1),
        lambda: r.power_mean((0, 2), (Fraction(1, 2), Fraction(1, 2)), 1),
        lambda: r.risk_mean((1,), (Fraction(1),), 0),
        lambda: r.temporal_aggregate(1, 2, 0),
        lambda: r.temporal_aggregate(1, 2, 2, Fraction(1)),
        lambda: r.preference_parameters(Fraction(3, 2)),
        lambda: r.observation_branches(Fraction(3, 2), Fraction(4, 5)),
        lambda: r.solve(Fraction(1, 2), 1, 0, Fraction(4, 5)),
        lambda: r.solve(Fraction(1, 2), 1, 4, Fraction(4, 5)),
    ):
        try:
            call()
        except ValueError:
            rejected += 1
        else:
            raise AssertionError("an invalid finite recursive profile was admitted")
    return rejected


def main():
    start = time.perf_counter()
    with localcontext() as context:
        context.prec = 70
        results = {"scope": "finite known-law non-entropic recursive feedback qualification",
                   "decimal_precision": context.prec, "benchmark_loaded": False,
                   "training_performed": False, "hcsn_executed": False,
                   "timing": timing_checks(), "derivatives": derivative_checks(),
                   "bellman": exhaustive_policies(), "invalid_profiles_rejected": reject_checks()}
    results["elapsed_seconds"] = time.perf_counter()-start
    target = Path(__file__).with_name("qualification.json")
    target.write_text(json.dumps(results, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"scope": results["scope"], "configurations": results["bellman"]["configurations"],
                      "policies": results["bellman"]["independent_policies_evaluated"],
                      "max_value_error": results["bellman"]["maximum_bellman_vs_enumeration_error"],
                      "derivatives": results["derivatives"],
                      "rejections": results["invalid_profiles_rejected"],
                      "elapsed_seconds": results["elapsed_seconds"]}))


if __name__ == "__main__":
    main()
