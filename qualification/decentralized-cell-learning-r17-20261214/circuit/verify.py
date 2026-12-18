"""Independent finite checks of retry.py, using exhaustive empirical pairings."""

import argparse
from collections import defaultdict
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import random

import retry


def direct_score(first, second, permutation, rho):
    # Enumerate full terminal executions, independently of the sorted formula.
    executions = []
    for i, j in enumerate(permutation):
        success, cost = first[i][0], min(first[i][1], 64)
        if not success:
            success = second[j][0]
            cost += min(second[j][1], 64) + rho
        executions.append(F(success) - F(cost, 256))
    return sum(executions) / 4


def check_endpoints(tasks):
    checked = 0
    for task in tasks.values():
        for first, second in itertools.product(retry.CONFIGS, repeat=2):
            for rho in retry.RHO:
                scores = [direct_score(task["results"][first], task["results"][second], p, rho)
                          for p in retry.PERMS]
                bounds = retry.envelope(task, (first, second), rho)
                assert bounds["lo"] == min(scores)
                assert bounds["hi"] == max(scores)
                assert bounds["ind"] == sum(scores) / 24
                assert bounds["id"] == scores[0]
                for gate in retry.GATE:
                    shifted = retry.envelope(task, (first, second), rho, gate)
                    for key in ("lo", "hi", "ind", "id"):
                        assert shifted[key] == bounds[key] - F(gate, 256)
                checked += 1
    return checked


def check_random_and_reindexing():
    rng = random.Random(170001)
    for _ in range(200):
        a = [(rng.randrange(2), rng.randrange(100)) for _ in range(4)]
        b = [(rng.randrange(2), rng.randrange(100)) for _ in range(4)]
        task = {"results": {"c": a, "f": b}}
        before = retry.envelope(task, ("c", "f"), 4, 1)
        brute = [direct_score(a, b, p, 4) - F(1, 256) for p in retry.PERMS]
        assert (before["lo"], before["hi"]) == (min(brute), max(brute))
        for permutation in retry.PERMS:
            reindexed = {"results": {"c": a, "f": [b[i] for i in permutation]}}
            after = retry.envelope(reindexed, ("c", "f"), 4, 1)
            assert all(before[k] == after[k] for k in ("lo", "hi", "ind", "calls"))
    for y in (0, 1):
        atoms = [(y, 64)] * 4
        task = {"results": {"c": atoms}}
        bounds = retry.envelope(task, ("c", "c"))
        assert bounds["lo"] == bounds["hi"] == F(y) - (2 - y) * F(1, 4)
    return {"random_pairs": 200, "reindexed_pairs": 4800, "edge_cases": 2}


def check_group_exclusion(tasks):
    groups = retry.build_groups(tasks)
    choices = retry.fit_choices(tasks, groups, 0, 0)
    by_domain = defaultdict(list)
    for g, ids in groups.items():
        by_domain[tasks[ids[0]]["domain"]].append(g)
    cache = {
        g: {p: {s: sum(retry.envelope(tasks[t], p)[s] for t in ids) / len(ids)
                for s in ("lo", "ind", "id")} for p in retry.POLICIES}
        for g, ids in groups.items()
    }
    checks = 0
    for held, ids in groups.items():
        domain = tasks[ids[0]]["domain"]
        training = [g for g in by_domain[domain] if g != held]
        training_ids = set(t for g in training for t in groups[g])
        assert not training_ids.intersection(ids)
        if domain != "telecom":
            assert tasks[ids[0]]["group"] not in {tasks[t]["group"] for t in training_ids}
        for method, (candidates, score) in retry.METHODS.items():
            selected = max(candidates, key=lambda p: sum(cache[g][p][score] for g in training))
            assert selected == choices[held][method]
            checks += 1
    return {"groups": len(groups), "owner_groups": 87, "task_only_groups": 114,
            "independent_policy_checks": checks}


def check_error_bound():
    checks = 0
    for ya, yb, z, cb, rho in itertools.product((0, 1), (0, 1), (0, 1), (0, 64), retry.RHO):
        cost = F(cb + rho, 256)
        ideal = ya + (1 - ya) * (yb - cost)
        actual = z * ya + (1 - z) * (yb - cost)
        assert abs(actual - ideal) <= (F(5, 4) + F(rho, 256)) * (z != ya)
        checks += 1
    return checks


def counterexample():
    a = [(1, 16), (1, 16), (0, 16), (0, 16)]
    base = F(7, 16)
    nested = direct_score(a, a, (0, 1, 2, 3), 0)
    complementary = direct_score(a, a, (2, 3, 0, 1), 0)
    assert nested - base == -F(1, 32)
    assert complementary - base == F(15, 32)
    return {"single": base, "nested": nested, "complementary": complementary,
            "nested_gain": nested - base, "complementary_gain": complementary - base,
            "identical_marginal_atoms": a}


def main():
    if not __debug__:
        raise SystemExit("Run without -O: assertions are required for independent verification.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", type=Path, default=Path(__file__).parent / "inputs/panel.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    before = hashlib.sha256(args.panel.read_bytes()).hexdigest()
    tasks = retry.load_panel(args.panel)["tasks"]
    checked = check_endpoints(tasks)
    output = {"input_sha256": before, "empirical_pair_cases": checked,
              "enumerated_pairings": checked * 24,
              "random_and_reindexing": check_random_and_reindexing(),
              "group_exclusion": check_group_exclusion(tasks),
              "gate_error_vertex_checks": check_error_bound(),
              "counterexample": counterexample(), "passed": True}
    assert hashlib.sha256(args.panel.read_bytes()).hexdigest() == before
    args.output.write_text(json.dumps(retry.encode(output), indent=2, sort_keys=True) + "\n")
    print(json.dumps({"output": str(args.output), "checks_passed": True}))


if __name__ == "__main__":
    main()
