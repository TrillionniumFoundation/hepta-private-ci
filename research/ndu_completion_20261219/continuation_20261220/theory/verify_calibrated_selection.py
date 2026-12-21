"""Known-law mathematical checks; no model, natural labels, or random trials."""

import hashlib
import json
from fractions import Fraction as F
from itertools import product
from math import comb
from pathlib import Path

from calibrated_selection import (
    Bounds, Observation, calibrate, rational_radius, round_risk_down, select,
    zero_failure_minimum_units,
)


HERE = Path(__file__).resolve().parent


def fraction(value):
    return {"exact": str(value), "decimal_display": float(value)}


def rows(n, failures, low=F(1, 4), high=F(1)):
    return tuple(Observation(str(i), F(i < failures),
                             high if i < failures else low,
                             high if i < failures else low) for i in range(n))


def main():
    checks, radius_cases = 0, 0
    for n, policies, alpha in product((1, 4, 12, 32, 129, 1024), (1, 2, 12), (F(1, 20), F(1, 10))):
        eps, k = rational_radius(n, 3 * policies, alpha)
        assert eps * eps >= F(k, 2 * n)
        assert F(1, 2**k) <= alpha / (3 * policies)
        assert (eps - F(1, 2**20)) ** 2 < F(k, 2 * n)
        checks, radius_cases = checks + 3, radius_cases + 1

    # Independent reference: all exact multinomial grid weights, without
    # using the pairwise interpolation formula from the selector.
    bounds = (Bounds("low", F(0), F(1), F(1)),
              Bounds("middle", F(2, 5), F(7, 10), F(7, 10)),
              Bounds("high", F(4, 5), F(1, 5), F(1, 5)))
    selected = select(bounds, F(3, 10))
    assert selected.moment_upper == F(7, 10)
    feasible_grid = []
    for a in range(41):
        for b in range(41 - a):
            weights = (F(a, 40), F(b, 40), F(40 - a - b, 40))
            risk = sum((w * row.risk_upper for w, row in zip(weights, bounds)), F(0))
            moment = sum((w * row.moment_upper for w, row in zip(weights, bounds)), F(0))
            if risk <= F(3, 10):
                assert selected.moment_upper <= moment
                feasible_grid.append(moment)
    assert min(feasible_grid) == selected.moment_upper
    checks += len(feasible_grid) + 2
    fractional = select(bounds, F(1, 3))
    for denominator in range(1, 65):
        rounded = round_risk_down(fractional, bounds, denominator)
        assert rounded.risk_upper <= fractional.risk_upper
        assert rounded.moment_upper <= fractional.moment_upper + F(4, 5 * denominator)
        checks += 2

    # Exact probability over two independent binomial counts. Cross-policy
    # independence is used to enumerate this example, not by the theorem.
    n, alpha, delta = 12, F(1, 10), F(3, 5)
    probabilities = (F(1, 10), F(4, 5))
    true_moments = (F(3, 4), F(17, 20))
    total, event_failure, selected_violation, eligible = F(0), F(0), F(0), F(0)
    for first, second in product(range(n + 1), repeat=2):
        probability = F(1)
        for count, p in zip((first, second), probabilities):
            probability *= comb(n, count) * p**count * (1 - p)**(n - count)
        assert F(0) <= probability <= F(1)
        policies = {
            "safe": rows(n, first, F(3, 4), F(3, 4)),
            "risky": rows(n, second),
        }
        calibrated = calibrate(policies, (F(1, 4), F(1)), alpha)
        truth = {"safe": (probabilities[0], true_moments[0]),
                 "risky": (probabilities[1], true_moments[1])}
        covered = all(truth[row.policy][0] <= row.risk_upper
                      and row.moment_lower <= truth[row.policy][1] <= row.moment_upper
                      for row in calibrated.bounds)
        event_failure += probability * (not covered)
        chosen = select(calibrated.bounds, delta)
        if chosen is not None:
            eligible += probability
            risk = sum((weight * truth[name][0] for name, weight in chosen.weights), F(0))
            selected_violation += probability * (risk > delta)
        total += probability
        checks += 1
    assert total == 1
    assert selected_violation <= event_failure <= alpha
    checks += 2

    # Four independent participants, each with eight identical tasks, versus
    # the invalid assumption that all 32 repeated rows are independent.
    four = calibrate({"fixed": rows(4, 0)}, (F(1, 4), F(1)), F(1, 20))
    repeated = calibrate({"fixed": rows(32, 0)}, (F(1, 4), F(1)), F(1, 20))
    assert select(four.bounds, F(1, 2)) is None
    assert select(repeated.bounds, F(1, 2)) is not None
    checks += 2
    twelve_four = calibrate({"policy_" + str(i): rows(4, 0) for i in range(12)},
                            (F(1, 4), F(1)), F(1, 20))
    assert all(row.risk_upper == 1 for row in twelve_four.bounds)
    assert select(twelve_four.bounds, F(1, 20)) is None
    checks += 2

    without_miss = calibrate({"fixed": rows(100, 0)}, (F(1, 4), F(1)), F(1, 20))
    with_miss = calibrate({"fixed": rows(100, 0)}, (F(1, 4), F(1)), F(1, 20), F(3, 20))
    assert select(without_miss.bounds, F(3, 10)) is not None
    assert select(with_miss.bounds, F(3, 10)) is None
    checks += 2

    for invalid in ({"x": rows(2, 0) + (rows(1, 0)[0],)},
                    {"x": rows(2, 0), "y": rows(3, 0)},
                    {"x": (Observation("u", F(0), F(0), F(1)),)}):
        try:
            calibrate(invalid, (F(1, 4), F(1)), F(1, 20))
        except ValueError:
            checks += 1
        else:
            raise AssertionError("invalid observations admitted")

    required = zero_failure_minimum_units(F(1, 20), F(1, 720))
    assert F(19, 20) ** required <= F(1, 720) < F(19, 20) ** (required - 1)
    checks += 1
    report = {
        "scope": "Known finite laws and exact rational reference checks; no natural model execution or population validation.",
        "checks": checks,
        "radius_configurations": radius_cases,
        "reference_grid_feasible_mixtures": len(feasible_grid),
        "lp_selected_weights": [(name, str(weight)) for name, weight in selected.weights],
        "lp_selected_moment_upper": fraction(selected.moment_upper),
        "binomial_count_pairs": (n + 1) ** 2,
        "binomial_simultaneous_coverage_failure_probability": fraction(event_failure),
        "binomial_selected_risk_violation_probability": fraction(selected_violation),
        "binomial_some_policy_eligible_probability": fraction(eligible),
        "four_independent_participant_radius": fraction(four.radius),
        "four_participants_twelve_policies_radius": fraction(twelve_four.radius),
        "invalid_thirty_two_independent_assumption_radius": fraction(repeated.radius),
        "zero_failure_scenario": {"policies": 12, "total_alpha": "1/20", "tail_budget": "1/720",
                                  "risk_limit": "1/20", "minimum_bernoulli_units": required},
        "source_sha256": {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()
                          for name in ("calibrated_selection.py", "verify_calibrated_selection.py")},
    }
    target = HERE / "verification_results.json"
    target.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
