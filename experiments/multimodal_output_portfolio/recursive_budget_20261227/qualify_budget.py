"""Independent exhaustive history-tree and hard-budget qualification."""

import argparse
from dataclasses import asdict, replace
from functools import lru_cache
import hashlib
import itertools
import json
from pathlib import Path
import random
import sys
import time

import mpmath as mp


def independent_values(stages, terminal, eta, budget):
    """Enumerate every feasible history-dependent subtree value in high precision."""
    def implicit(q, driver):
        dt, c, rho, gamma = map(mp.mpf, [driver.dt, driver.c, driver.rho, driver.gamma])
        a, b, d = 1 + dt * rho, dt * gamma, q + dt * c
        if b == 0:
            return d / a
        low, high = (d - b) / a, (d + b) / a
        for _ in range(230):
            mid = (low + high) / 2
            if a * mid + b * mp.tanh(mid) > d:
                high = mid
            else:
                low = mid
        return (low + high) / 2

    @lru_cache(None)
    def all_values(stage, state, remaining):
        if stage == len(stages):
            return (mp.mpf(terminal[state]),)
        results = []
        for action in stages[stage][state]:
            if any(outcome.cost > remaining for outcome in action.outcomes):
                continue
            options = [all_values(stage + 1, outcome.successor, remaining - outcome.cost)
                       for outcome in action.outcomes]
            if any(not option for option in options):
                continue
            total = sum(outcome.count for outcome in action.outcomes)
            for chosen in itertools.product(*options):
                moment = sum(mp.mpf(outcome.count) / total *
                             mp.exp(-mp.mpf(eta) * (mp.mpf(outcome.reward) + value))
                             for outcome, value in zip(action.outcomes, chosen))
                results.append(implicit(-mp.log(moment) / mp.mpf(eta), action.driver))
                if len(results) > 65536:
                    raise ValueError("Independent history-tree enumeration exceeded its work bound")
        return tuple(results)

    return all_values(0, 0, budget)


def main(args):
    started = time.perf_counter()
    sys.path.insert(0, str(args.driver_dir))
    import recursive_driver as rd
    import budget_driver as bd

    mp.mp.dps = 70
    rng = random.Random(2026122709)
    result = {"schema": "hepta.ndu.pathwise-budget-qualification.v1",
              "scope": "Finite declared synthetic joint laws; no actual model fitting or new population evaluation",
              "source_sha256": {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in
                                [("budget_driver.py", Path(bd.__file__)),
                                 ("recursive_driver.py", Path(rd.__file__)),
                                 ("qualify_budget.py", Path(__file__))]},
              "checks": [], "all_checks_passed": False}
    args.output.parent.mkdir(parents=True, exist_ok=True)

    def save():
        args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")

    try:
        comparisons = []
        for model_index in range(4):
            sizes = [1, 2, 1, 2]
            terminal = [rng.uniform(-.2, .2) for _ in range(2)]
            stages = []
            for stage in range(3):
                layer = []
                for state in range(sizes[stage]):
                    actions = []
                    for action in range(2):
                        driver = rd.Driver(.2, rng.uniform(-.05, .05), .1, .35)
                        outcomes = tuple(bd.BudgetOutcome(
                            rng.randint(1, 4), branch % sizes[stage + 1],
                            rng.uniform(-.1, .3) + .25 * action,
                            0 if action == 0 else rng.randint(0, 2)) for branch in range(2))
                        actions.append(bd.BudgetAction("hold" if action == 0 else "refine", driver, outcomes))
                    layer.append(tuple(actions))
                stages.append(tuple(layer))
            previous = None
            rows = []
            for budget in range(5):
                solution = bd.solve_budget(stages, terminal, budget, eta=1.7)
                values = independent_values(stages, terminal, 1.7, budget)
                if not values or not solution["feasible"]:
                    raise AssertionError("The explicit zero-cost action must remain feasible")
                error = float(abs(mp.mpf(solution["root_value"]) - max(values)))
                if error > 3e-12:
                    raise AssertionError("Budget DP disagrees with exhaustive high-precision policies")
                if previous is not None and solution["root_value"] < previous - 3e-12:
                    raise AssertionError("More available budget lowered the optimum")
                previous = solution["root_value"]
                paths = bd.audit_policy_paths(stages, terminal, solution)
                if paths["maximum_path_cost"] > budget or paths["total_probability"] != [1, 1]:
                    raise AssertionError("Hard budget or exact probability accounting failed")
                rows.append({"budget": budget, "value": solution["root_value"],
                             "reference_max_70_digit": str(max(values)), "error": error,
                             "history_policy_count": len(values),
                             "all_history_policy_values_70_digit": [str(v) for v in values],
                             "policy_paths": paths, "visited_product_states": solution["visited_product_states"]})
            comparisons.append({"model_index": model_index,
                                "stages": [[[asdict(a) for a in actions] for actions in layer] for layer in stages],
                                "terminal": terminal, "budgets": rows})
            result["finite_models"] = comparisons
            save()
        result["checks"].append("20 complete history-policy enumerations, monotone budget values and every selected path")
        save()
        qualify_edges(result, bd, rd)
        result["all_checks_passed"] = True
    except Exception as exc:
        result["failure"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        result["wall_seconds"] = time.perf_counter() - started
        save()


def qualify_edges(result, bd, rd):
    identity = rd.Driver(0.0, 0.0, 0.0, 0.0)

    def action(name, outcomes):
        return bd.BudgetAction(name, identity, tuple(bd.BudgetOutcome(*x) for x in outcomes))

    stop = action("STOP", [(1, 0, 0.0, 0)])
    gamble = action("uncertain_cost", [(1, 0, 1.0, 0), (1, 0, 1.0, 2)])
    example = [((stop, gamble),)]
    solution = bd.solve_budget(example, [0.0], 1)
    if solution["root_value"] != 0 or solution["nodes"][0]["selected_action"] != 0:
        raise AssertionError("An expected-cost-only feasible action bypassed the hard budget")
    result["expected_budget_is_not_pathwise_budget"] = {
        "initial_budget": 1, "gamble_expected_cost_exact": [1, 1],
        "gamble_overspend_probability_exact": [1, 2],
        "gamble_entropic_value_with_only_expected_budget": 1.0,
        "hard_budget_plan": solution}
    refine = action("REFINE", [(1, 0, 2.0, 1)])
    model_a = [((action("joint_A", [(1, 0, 0.0, 0), (1, 0, 2.0, 1)]),),),
               ((stop, refine),)]
    model_b = [((action("joint_B", [(1, 0, 2.0, 0), (1, 0, 0.0, 1)]),),),
               ((stop, refine),)]
    solutions = [bd.solve_budget(m, [0.0], 1) for m in (model_a, model_b)]
    reference = [max(independent_values(m, [0.0], 2.0, 1)) for m in (model_a, model_b)]
    for s, v in zip(solutions, reference):
        if abs(mp.mpf(s["root_value"]) - v) > mp.mpf("3e-12"):
            raise AssertionError("Joint-cost example disagrees with exhaustive reference")
    if not solutions[0]["root_value"] > solutions[1]["root_value"] + 1:
        raise AssertionError("Joint-cost counterexample did not separate the laws")
    for s in solutions:
        branches = {row["remaining_budget"]: row["selected_action"]
                    for row in s["nodes"] if row["stage"] == 1}
        if branches != {0: 0, 1: 1}:
            raise AssertionError("Policy did not condition on actual remaining budget")
    result["same_marginals_different_joint_law"] = {
        "same_root_reward_marginal": [[0, 1, 2], [2, 1, 2]],
        "same_root_cost_marginal": [[0, 1, 2], [1, 1, 2]],
        "root_values": [s["root_value"] for s in solutions],
        "reference_values_70_digit": [str(v) for v in reference],
        "plans": solutions,
        "meaning": "Equal separate reward and cost laws do not determine the joint budget recursion"}
    maximum = 2**64 - 1
    huge = [((action("first", [(1, 0, 1.0, maximum - 1)]),),),
            ((action("last", [(1, 0, 1.0, 1)]),),)]
    huge_solution = bd.solve_budget(huge, [0.0], maximum)
    huge_paths = bd.audit_policy_paths(huge, [0.0], huge_solution)
    if huge_paths["maximum_path_cost"] != maximum or huge_paths["paths"][0]["remaining_budget"] != 0:
        raise AssertionError("Unsigned 64-bit maximum was rounded or overflowed")
    result["u64_sparse_budget"] = {"plan": huge_solution, "path_audit": huge_paths}
    impossible = [((stop,),), ((action("mandatory", [(1, 0, 0.0, 1)]),),)]
    no_plan = bd.solve_budget(impossible, [0.0], 0)
    if no_plan["feasible"] or no_plan["root_value"] is not None:
        raise AssertionError("An infeasible continuation was silently given zero utility")
    result["infeasible_successor"] = no_plan
    rejected = []
    bad_outcomes = [bd.BudgetOutcome(1, 0, 0.0, -1),
                    bd.BudgetOutcome(1, 0, 0.0, True),
                    bd.BudgetOutcome(0, 0, 0.0, 0),
                    bd.BudgetOutcome(1, 2, 0.0, 0)]
    calls = [("budget_" + repr(x), lambda x=x: bd.solve_budget(example, [0.0], x))
             for x in (-1, True, 1.5, 2**64)]
    for index, outcome in enumerate(bad_outcomes):
        bad = [((replace(stop, outcomes=(outcome,)),),)]
        calls.append(("outcome_" + str(index), lambda bad=bad: bd.solve_budget(bad, [0.0], 1)))
    calls += [("product_work_limit", lambda: bd.solve_budget(huge, [0.0], maximum, max_product_states=1)),
              ("path_work_limit", lambda: bd.audit_policy_paths(model_a, [0.0], solutions[0], max_paths=1)),
              ("empty_stage", lambda: bd.solve_budget([()], [0.0], 0)),
              ("boolean_work_limit", lambda: bd.solve_budget(example, [0.0], 1, max_product_states=True))]
    for name, call in calls:
        try:
            call()
        except ValueError as exc:
            rejected.append({"profile": name, "reason": str(exc)})
        else:
            raise AssertionError("Invalid or exhausted profile was accepted: " + name)
    result["rejected_profiles"] = rejected
    result["checks"] += ["expected versus pathwise constraint counterexample",
                         "joint reward/cost law and dynamically contingent choices",
                         "sparse exact u64 maximum", "infeasible continuation propagation",
                         "12 invalid or exhausted profiles fail explicitly"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args())
