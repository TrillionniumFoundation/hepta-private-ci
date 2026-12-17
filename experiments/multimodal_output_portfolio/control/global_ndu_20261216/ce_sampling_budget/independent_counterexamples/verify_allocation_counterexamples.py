"""Two declared cost-aware allocation counterexamples; no search or training."""

import argparse
from decimal import Decimal as D, getcontext
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import platform
import time


getcontext().prec = 80
CASES = (
    ("two_coordinates", (F(1), F(4, 3)), (2, 3), 8, (2, 1), (1, 2)),
    ("greedy_spends_all", (F(1), F(4, 3), F(1, 10)), (2, 3, 1),
     9, (2, 1, 2), (1, 2, 1)),
)


def dec(x):
    return D(x.numerator) / D(x.denominator) if isinstance(x, F) else D(x)


def objective(a, counts):
    return sum((dec(weight) / dec(n).sqrt() for weight, n in zip(a, counts)), D(0))


def cost(c, counts):
    return sum(price * n for price, n in zip(c, counts))


def solve_case(case):
    name, a, c, budget, expected_greedy, expected_optimal = case
    minimum = (1,) * len(a)
    base = cost(c, minimum)
    worlds = []
    limits = [range(1, 2 + (budget - base) // price) for price in c]
    for counts in itertools.product(*limits):
        spent = cost(c, counts)
        if spent <= budget:
            worlds.append({"M": counts, "cost": spent, "objective": objective(a, counts)})
    optimal = min(worlds, key=lambda row: (row["objective"], row["M"]))
    counts, trace = list(minimum), []
    while True:
        candidates = []
        for i, (weight, price) in enumerate(zip(a, c)):
            if cost(c, counts) + price <= budget:
                gain = dec(weight) * (1 / D(counts[i]).sqrt() - 1 / D(counts[i]+1).sqrt())
                candidates.append({"coordinate": i, "cost": price,
                                   "gain": gain, "gain_per_cost": gain / price})
        if not candidates:
            break
        winner = max(candidates, key=lambda row: (row["gain_per_cost"], -row["coordinate"]))
        trace.append({"before": tuple(counts), "affordable_candidates": candidates,
                      "chosen_coordinate": winner["coordinate"]})
        counts[winner["coordinate"]] += 1
    assert tuple(counts) == expected_greedy and optimal["M"] == expected_optimal
    delta = 1 - 1 / D(2).sqrt()
    exact_gap_factor = F(1, 3) if len(a) == 2 else F(7, 30)
    gap = objective(a, counts) - optimal["objective"]
    assert gap > 0 and abs(gap - dec(exact_gap_factor) * delta) < D("1e-70")
    rho = ((D(9) / 8).ln() * 2 / 3).exp()
    continuous = (8 * rho / (3 + 2*rho), 8 / (3 + 2*rho))
    if len(a) == 3:
        continuous += (D(1),)
    multiplier = 1 / (4 * continuous[0] * continuous[0].sqrt())
    assert all(1 < x < 2 for x in continuous[:2])
    for i, (weight, price, n) in enumerate(zip(a, c, continuous)):
        marginal = dec(weight) / (2 * price * n * n.sqrt())
        assert abs(marginal-multiplier) < D("1e-70") if i < 2 else marginal < multiplier
    assert abs(sum(price*n for price, n in zip(c, continuous))-budget) < D("1e-70")
    floored = tuple(int(n) for n in continuous)
    assert floored == minimum and cost(c, floored) <= budget
    continuous_value, floor_value = objective(a, continuous), objective(a, floored)
    assert continuous_value <= optimal["objective"] <= floor_value
    assert floor_value <= D(2).sqrt() * continuous_value
    return {"case": name, "a": a, "c": c, "m": minimum, "d": minimum,
            "budget": budget, "minimum_cost": base, "all_feasible_allocations": worlds,
            "greedy_trace": trace, "greedy_M": tuple(counts), "greedy_cost": cost(c, counts),
            "greedy_value": objective(a, counts), "integer_optimum": optimal,
            "greedy_minus_optimal": gap, "analytic_gap_factor_times_delta": exact_gap_factor,
            "delta": delta, "continuous_M": continuous, "continuous_lambda": multiplier,
            "continuous_value": continuous_value, "continuous_floor": floored,
            "floor_cost": cost(c, floored), "floor_value": floor_value,
            "floor_to_continuous_ratio": floor_value / continuous_value}


def encode(value):
    if isinstance(value, F):
        return {"numerator": value.numerator, "denominator": value.denominator}
    if isinstance(value, D):
        return str(value)
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(item) for item in value]
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    rows = [solve_case(case) for case in CASES]
    total = sum(len(row["all_feasible_allocations"]) for row in rows)
    assert total == 10
    result = {"schema": "hepta-fixed-allocation-counterexamples-v1", "complete": True,
              "cases": rows, "finite_allocations": total, "decimal_precision": 80,
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "python_version": platform.python_version(), "elapsed_seconds": time.perf_counter()-started,
              "scope": "exact rational feasibility; Decimal displays corroborate the analytic proof",
              "ledger": {"random_draws": 0, "model_calls": 0, "training_updates": 0,
                         "scientific_trials": 0, "parameter_searches": 0}}
    args.output.write_text(json.dumps(encode(result), indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps({"complete": True, "cases": len(rows), "finite_allocations": total,
                      "source_sha256": result["source_sha256"], "output_bytes": args.output.stat().st_size,
                      "elapsed_seconds": result["elapsed_seconds"]}))


if __name__ == "__main__":
    main()
