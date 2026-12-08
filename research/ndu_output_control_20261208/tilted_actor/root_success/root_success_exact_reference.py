"""One exact two-outcome check of root-success formulas; no NN or randomness."""

import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path


def exact(value):
    if isinstance(value, F):
        return f"{value.numerator}/{value.denominator}"
    if isinstance(value, dict):
        return {key: exact(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [exact(item) for item in value]
    return value


def run():
    # Parameter p controls the probability of the first row, evaluated at p=1/2.
    p = F(1, 2)
    rows = [(p, F(1, 2), F(1, 2)/p, F(100)),
            (1-p, F(1), -F(1)/(1-p), F(1))]
    q = sum(mass*x for mass, x, _, _ in rows)
    dq = sum(mass*d for mass, _, d, _ in rows)
    mean_cost = sum(mass*cost for mass, _, _, cost in rows)
    accepted = [(mass*x/q, -d/x, cost) for mass, x, d, cost in rows]
    mean_g = sum(mass*g for mass, g, _ in accepted)
    second_g = sum(mass*g*g for mass, g, _ in accepted)
    wrong_without_division = sum(mass*x*(-d)/q for mass, x, d, _ in rows)
    assert q == F(3, 4) and dq == -F(1, 2) and mean_g == F(2, 3)
    assert wrong_without_division == 1 and wrong_without_division != mean_g

    outcomes = []
    def branch(mass, spent, attempt):
        for probability, x, d, cost in rows:
            outcomes.append((mass*probability*x, -d/x, spent+cost, attempt))
            failed = mass*probability*(1-x)
            if not failed:
                continue
            if attempt == 2:
                outcomes.append((failed, F(0), spent+cost, attempt))
            else:
                branch(failed, spent+cost, attempt+1)
    branch(F(1), F(0), 1)
    assert sum(row[0] for row in outcomes) == 1 and len(outcomes) == 5
    capped_mean = sum(mass*g for mass, g, _, _ in outcomes)
    capped_cost = sum(mass*cost for mass, _, cost, _ in outcomes)
    capped_second = sum(mass*g*g for mass, g, _, _ in outcomes)
    r = 1-q
    assert capped_mean == -(1-r*r)*dq/q == F(5, 8)
    assert capped_cost == (1-r*r)*mean_cost/q == F(505, 8)
    assert capped_second == (1-r*r)*second_g == F(15, 4)
    # Independent value stream; two failures still return the capped count 2.
    count_law = [(q, F(1)), (r, F(2))]
    h_cap = sum(mp*mc*g*count for (mp, g, _, _), (mc, count)
                in itertools.product(outcomes, count_law))
    primitive_derivative = -dq*sum(r**(i+j) for i in range(2) for j in range(2))
    assert h_cap == primitive_derivative == F(25, 32)
    accepted_cost = sum(mass*cost for mass, _, cost in accepted)
    wrong_cost_independence = accepted_cost/q
    assert mean_cost/q == F(202, 3) and wrong_cost_independence == F(136, 3)
    assert wrong_cost_independence != mean_cost/q
    return {"schema": "hepta.root-success.exact-two-outcome-reference.v1", "status": "passed",
            "scope": "One generic positive root law; not a native/proper-pair population run",
            "q": q, "dq": dq, "log_H_gradient": mean_g,
            "missing_X_division_wrong_gradient": wrong_without_division,
            "success_gradient_second_moment": second_g,
            "all_root_expected_cost": mean_cost/q,
            "wrong_success_cost_times_expected_count": wrong_cost_independence,
            "cap_N": 2, "cap_K": 2, "complete_cap_outcomes": len(outcomes),
            "cap_log_gradient": capped_mean, "cap_cost": capped_cost,
            "cap_log_second_moment": capped_second, "cap_H_gradient": h_cap,
            "random_draws": 0, "neural_calls": 0, "optimizer_updates": 0, "provider_calls": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = exact(run())
    result["source_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    with Path(args.output).open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
