"""Exact comparison to the separately qualified vertex-enumeration LP."""

import argparse
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import random
import time

import parametric_frontier as frontier


REFERENCE_SHA = "48102962100b9122eae3f9ddf411218ff6e3f999adc528539d1a1cda0ef26c7e"


def main(args):
    started = time.monotonic()
    path = args.reference_directory / "portfolio_method.py"
    if hashlib.sha256(path.read_bytes()).hexdigest() != REFERENCE_SHA:
        raise ValueError("Reference is not the frozen R5 vertex enumeration")
    spec = importlib.util.spec_from_file_location("independent_vertex_portfolio", path)
    reference = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reference)
    rng = random.Random(2026122718)
    profiles = [([1, 1, 1], [3, 2, 1]), ([1, 2, 3], [2, 2, 2]),
                ([1, 2, 3], [4, 3, 2]), ([0, 1, 2, 3], [5, 4, 2, 1]),
                ([0, 0, 2, 4], [5, 3, 4, 2])]
    for _ in range(48):
        count = rng.randint(1, 9)
        profiles.append(([Fraction(rng.randint(0, 36), rng.randint(1, 7)) for _ in range(count)],
                         [Fraction(rng.randint(1, 32), rng.randint(1, 7)) for _ in range(count)]))
    records, count_checks, infeasible = [], 0, 0
    for index, (costs, moments) in enumerate(profiles):
        costs, moments = list(map(Fraction, costs)), list(map(Fraction, moments))
        names = ["p" + str(j) for j in range(len(costs))]
        actual = frontier.build_frontier(names, moments, costs)
        budgets = {min(costs) - Fraction(1, 7), max(costs) + Fraction(1, 7), *costs}
        budgets |= {(a + b) / 2 for a in costs for b in costs}
        for knot in actual["knots"]:
            budgets |= {frontier.unpacked(knot["cost"]) - Fraction(1, 1001),
                        frontier.unpacked(knot["cost"]) + Fraction(1, 1001)}
        outcomes = []
        for budget in sorted(budgets):
            got = frontier.evaluate(actual, budget)
            expected = reference.solve_portfolio(names, moments, costs, budget)
            if got["status"] != expected["status"]:
                raise AssertionError("Infeasibility differs from independent LP vertices")
            item = {"budget": frontier.packed(budget), "status": got["status"]}
            if got["status"] == "optimal":
                value, compute = frontier.unpacked(got["moment"]), frontier.unpacked(got["expected_cost"])
                if (value != reference.unpacked(expected["objective_moment"])
                        or compute != reference.unpacked(expected["expected_compute"])):
                    raise AssertionError("Parametric result differs from independent exact LP")
                weights = {x["name"]: frontier.unpacked(x["weight"]) for x in got["weights"]}
                if (sum(weights.values()) != 1 or min(weights.values()) <= 0 or compute > budget
                        or sum(weights.get(n, 0) * c for n, c in zip(names, costs)) != compute
                        or sum(weights.get(n, 0) * m for n, m in zip(names, moments)) != value):
                    raise AssertionError("Whole-policy weights do not attain the stated value")
                item.update(moment=frontier.packed(value), expected_cost=frontier.packed(compute))
            else:
                infeasible += 1
            outcomes.append(item)
            count_checks += 1
        records.append({"case": index, "frontier": actual, "complete_budget_comparisons": outcomes})
    rejects = []
    for name, call in [
        ("empty", lambda: frontier.build_frontier([], [], [])),
        ("duplicate", lambda: frontier.build_frontier(["a", "a"], [1, 2], [1, 2])),
        ("zero_moment", lambda: frontier.build_frontier(["a"], [0], [1])),
        ("negative_cost", lambda: frontier.build_frontier(["a"], [1], [-1])),
        ("boolean_coefficient", lambda: frontier.build_frontier(["a"], [True], [1])),
        ("nonfinite", lambda: frontier.build_frontier(["a"], [float("inf")], [1])),
    ]:
        try:
            call()
        except ValueError as error:
            rejects.append({"name": name, "reason": str(error)})
        else:
            raise AssertionError("Invalid coefficient profile accepted")
    result = {"schema": "hepta.ndu.parametric-frontier-qualification.v1", "all_passed": True,
              "random_seed": 2026122718, "profiles": len(records), "exact_LP_comparisons": count_checks,
              "infeasible_comparisons": infeasible, "records": records, "rejected_profiles": rejects,
              "new_data_or_model_generation": False, "wall_seconds": time.monotonic() - started,
              "source_sha256": {name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
                                 for name in ("parametric_frontier.py", "qualify_frontier.py")}}
    result["source_sha256"]["reference_portfolio_method.py"] = REFERENCE_SHA
    args.output.write_text(json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("records", "rejected_profiles")}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-directory", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args())
