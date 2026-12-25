"""Exact finite-policy reference for constrained pooled-CVaR occupancy planning.

All cases are deterministic synthetic arithmetic fixtures. This program does
not read checkpoints, generate Hepta worlds, fit parameters, or select an edit.
"""

import hashlib
import itertools
import json
import sys
import time
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import scipy
from scipy.optimize import linprog

HERE = Path(__file__).resolve().parent
ETA_SOURCE = HERE.parent / "ndu_eta" / "qualify_eta_global.py"
ETA_SHA = "74ac8f1bc0bafe498d57c4864613b97ec29ce7c67be903ac9a36d3b6ee1f53d7"
assert hashlib.sha256(ETA_SOURCE.read_bytes()).hexdigest() == ETA_SHA
sys.path.insert(0, str(ETA_SOURCE.parent))
from qualify_eta_global import (ALPHA, GAMMA, LAMBDA, COST, World, merge_pmf,
                               policy_pmfs, successors, terminal, value_at_eta)


def statistics(pmf):
    assert sum(mass for _, mass in pmf) == 1
    mean = sum(reward * mass for (reward, _), mass in pmf)
    calls = sum(calls * mass for (_, calls), mass in pmf)
    losses = {}
    for (reward, _), mass in pmf:
        losses[-reward] = losses.get(-reward, F(0)) + mass
    remaining, integral = 1 - ALPHA, F(0)
    for loss, mass in sorted(losses.items(), reverse=True):
        take = min(remaining, mass)
        integral += take * loss
        remaining -= take
        if not remaining:
            break
    assert remaining == 0
    risk = integral / (1 - ALPHA)
    return {"mean": mean, "risk": risk, "calls": calls,
            "J": mean - GAMMA * risk - COST * calls}


def hinge(pmf, eta):
    return sum(mass * max(-reward - eta, F(0))
               for (reward, _), mass in pmf)


def square_solve(matrix, rhs):
    n = len(rhs)
    a = [list(row) + [value] for row, value in zip(matrix, rhs)]
    for column in range(n):
        pivot = next((i for i in range(column, n) if a[i][column]), None)
        if pivot is None:
            return None
        a[column], a[pivot] = a[pivot], a[column]
        divisor = a[column][column]
        a[column] = [v / divisor for v in a[column]]
        for i in range(n):
            if i != column and a[i][column]:
                multiplier = a[i][column]
                a[i] = [v - multiplier * w for v, w in zip(a[i], a[column])]
    return tuple(row[-1] for row in a)


def reference_lp(pmfs, eta, budgets):
    """Exhaust all rational vertices in the finite policy-mixture simplex.

There are three inequalities and one simplex equality, so every vertex has
support at most four. Singular active sets are skipped; all nonsingular
supports/active sets are enumerated, including degenerate vertices.
"""
    stats = [statistics(p) for p in pmfs]
    hs = [hinge(p, eta) for p in pmfs]
    rows = [[-s["mean"] for s in stats], [s["calls"] for s in stats], hs]
    bound = [-budgets["mean"], budgets["calls"],
             (1 - ALPHA) * (budgets["risk"] - eta)]
    objective = [s["mean"] - LAMBDA * h - COST * s["calls"]
                 for s, h in zip(stats, hs)]
    best, chosen, systems, feasible = None, None, 0, 0
    for count in range(1, min(4, len(pmfs)) + 1):
        for support in itertools.combinations(range(len(pmfs)), count):
            for active in itertools.combinations(range(3), count - 1):
                matrix = [[F(1)] * count] + [[rows[j][i] for i in support]
                                             for j in active]
                rhs = [F(1)] + [bound[j] for j in active]
                weights = square_solve(matrix, rhs)
                systems += 1
                if weights is None or any(v < 0 for v in weights):
                    continue
                if any(sum(rows[j][i] * w for i, w in zip(support, weights)) > bound[j]
                       for j in range(3)):
                    continue
                feasible += 1
                value = sum(objective[i] * w for i, w in zip(support, weights)) - GAMMA * eta
                if best is None or value > best:
                    best, chosen = value, (support, weights)
    if best is None:
        return {"feasible": False, "systems": systems, "feasible_vertices": 0}
    support, weights = chosen
    pmf = merge_pmf([(w, pmfs[i]) for i, w in zip(support, weights) if w])
    measured = statistics(pmf)
    assert measured["mean"] >= budgets["mean"]
    assert measured["risk"] <= budgets["risk"]
    assert measured["calls"] <= budgets["calls"]
    assert value_at_eta(pmf, eta) == best
    return {"feasible": True, "value": best, "pmf": pmf,
            "statistics": measured, "support": [(i, w) for i, w in zip(support, weights) if w],
            "systems": systems, "feasible_vertices": feasible}


def occupancy_problem(worlds, root_weights, eta, budgets):
    seen = set()
    stack = [(i, (w.prior, F(0), w.horizon)) for i, w in enumerate(worlds)]
    while stack:
        key = stack.pop()
        if key in seen:
            continue
        seen.add(key)
        i, node = key
        if node[2]:
            for action in ("read", "reset"):
                stack.extend((i, child) for _, child in successors(worlds[i], node, action))
    states = sorted(seen, key=lambda key: (key[0], -key[1][2], key[1][0], key[1][1]))
    index = {key: i for i, key in enumerate(states)}
    actions = []
    for state, (wi, node) in enumerate(states):
        p, fee, remaining = node
        for action in ("stop", "put", "call"):
            actions.append((state, action, (), terminal(p, fee, action)))
        if remaining:
            for action in ("read", "reset"):
                branches = tuple((prob, index[(wi, child)])
                                 for prob, child in successors(worlds[wi], node, action))
                actions.append((state, action, branches, ()))
    n, k = len(states), len(actions)
    flow = [[F(0) for _ in range(k)] for _ in range(n)]
    initial = [F(0)] * n
    for wi, world in enumerate(worlds):
        initial[index[(wi, (world.prior, F(0), world.horizon))]] = root_weights[wi]
    means, hs = [], []
    for column, (state, action, branches, pmf) in enumerate(actions):
        flow[state][column] += 1
        for probability, child in branches:
            flow[child][column] -= probability
        means.append(sum(reward * mass for (reward, _), mass in pmf))
        hs.append(hinge(pmf, eta))
    inequalities = [[-v for v in means], [F(1)] * k, hs]
    bounds = [-budgets["mean"], budgets["calls"],
              (1 - ALPHA) * (budgets["risk"] - eta)]
    objective = [m - LAMBDA * h - COST for m, h in zip(means, hs)]
    return {"worlds": worlds, "states": states, "actions": actions,
            "D": flow, "nu": initial, "A": inequalities, "b": bounds,
            "c": objective, "means": means, "hinges": hs,
            "occupancy_mass_bound": F(max(w.horizon for w in worlds) + 1)}


def dual_upper(problem, y, z, eta):
    """Exact residual correction for any finite y and nonnegative z."""
    assert len(y) == len(problem["D"]) and len(z) == 3 and all(v >= 0 for v in z)
    residual = [c - sum(row[j] * yi for row, yi in zip(problem["D"], y))
                - sum(row[j] * zi for row, zi in zip(problem["A"], z))
                for j, c in enumerate(problem["c"])]
    positive = max([F(0)] + residual)
    uncorrected = sum(v * yi for v, yi in zip(problem["nu"], y))
    uncorrected += sum(v * zi for v, zi in zip(problem["b"], z)) - GAMMA * eta
    upper = uncorrected + problem["occupancy_mass_bound"] * positive
    return {"upper": upper, "uncorrected": uncorrected, "max_positive_residual": positive}


def replay_numeric_policy(problem, x, budgets, eta):
    """Convert finite nonnegative numerical action masses to an exact policy.

The source LP vector is not declared feasible. The actual normalized policy
is replayed with rational transitions and independently checked afterwards.
"""
    if not all(np.isfinite(v) for v in x):
        raise ValueError("nonfinite LP vector")
    candidate = [max(F(0), F.from_float(float(v))) for v in x]
    flow = list(problem["nu"])
    actual = [F(0)] * len(x)
    terminal_terms = []
    state_order = sorted(range(len(problem["states"])), key=lambda i: -problem["states"][i][1][2])
    for state in state_order:
        choices = [j for j, a in enumerate(problem["actions"]) if a[0] == state]
        mass = sum(candidate[j] for j in choices)
        policy = {j: candidate[j] / mass for j in choices} if mass else {choices[0]: F(1)}
        wi, node = problem["states"][state]
        total_calls = problem["worlds"][wi].horizon - node[2] + 1
        for j, probability in policy.items():
            weight = flow[state] * probability
            actual[j] = weight
            _, _, branches, pmf = problem["actions"][j]
            for transition, child in branches:
                flow[child] += weight * transition
            if pmf:
                terminal_terms.append((weight, tuple(((reward, total_calls), q)
                                                     for (reward, _), q in pmf)))
    assert all(sum(row[j] * actual[j] for j in range(len(actual))) == rhs
               for row, rhs in zip(problem["D"], problem["nu"]))
    pmf = merge_pmf(terminal_terms)
    stats = statistics(pmf)
    assert stats["calls"] == sum(actual)
    assert stats["mean"] == sum(m * v for m, v in zip(problem["means"], actual))
    assert hinge(pmf, eta) == sum(h * v for h, v in zip(problem["hinges"], actual))
    violations = {"mean": max(F(0), budgets["mean"] - stats["mean"]),
                  "risk": max(F(0), stats["risk"] - budgets["risk"]),
                  "calls": max(F(0), stats["calls"] - budgets["calls"])}
    return {"feasible_exact_replay": not any(violations.values()),
            "violations": violations, "statistics": stats}


def read_best(world):
    assert world.horizon == 1
    terms = []
    for probability, node in successors(world, (world.prior, F(0), 1), "read"):
        p, fee, _ = node
        terms.append((probability, terminal(p, fee, "call" if p >= F(1, 2) else "put")))
    return merge_pmf(terms, 1)


def fixtures():
    rows = []
    for name, world, weight in [
        ("noisy_half_read", World(F(1,2), F(4,5), F(1,10), F(1,20), 1), F(1,2)),
        ("randomization_required", World(F(1,2), F(1), F(2,5), F(1,20), 1), F(1,2)),
        ("three_budget_case", World(F(3,5), F(9,10), F(3,100), F(1,50), 1), F(3,4)),
    ]:
        parent = merge_pmf([(weight, read_best(world)),
                           (1-weight, terminal(world.prior, F(0), "stop"))])
        rows.append((name, [world], [F(1)], parent))
    world = World(F(4,5), F(7,10), F(1,20), F(1,50), 1)
    parent = merge_pmf([(F(1,2), read_best(world)),
                       (F(1,2), terminal(world.prior, F(0), "call"))])
    rows.append(("redundant_read_is_removable", [world], [F(1)], parent))
    world = World(F(1,2), F(1,2), F(0), F(0), 0)
    rows.append(("eta_feasibility_is_not_Lipschitz", [world], [F(1)], terminal(world.prior, F(0), "stop")))
    worlds = [World(F(9,10), F(1,2), F(0), F(0), 0),
              World(F(2,5), F(1,2), F(0), F(0), 0)]
    parent = merge_pmf([(F(1,2), terminal(worlds[0].prior, F(0), "call")),
                       (F(1,2), terminal(worlds[1].prior, F(0), "stop"))])
    rows.append(("two_world_shared_eta", worlds, [F(1,2), F(1,2)], parent))
    return rows


def run_case(name, worlds, weights, parent):
    menus = [policy_pmfs(w) for w in worlds]
    policies = tuple(dict.fromkeys(merge_pmf(list(zip(weights, choices)))
                                  for choices in itertools.product(*menus)))
    atoms = sorted({-reward for pmf in policies for (reward, _), mass in pmf if mass})
    budgets = statistics(parent)
    deterministic = [statistics(pmf) for pmf in policies
                     if statistics(pmf)["mean"] >= budgets["mean"]
                     and statistics(pmf)["risk"] <= budgets["risk"]
                     and statistics(pmf)["calls"] <= budgets["calls"]]
    records, best, best_reference = [], None, None
    for eta in atoms:
        reference = reference_lp(policies, eta, budgets)
        problem = occupancy_problem(worlds, weights, eta, budgets)
        to_float = lambda rows: np.asarray(rows, dtype=np.float64)
        result = linprog(-to_float(problem["c"]), A_ub=to_float(problem["A"]),
                         b_ub=to_float(problem["b"]), A_eq=to_float(problem["D"]),
                         b_eq=to_float(problem["nu"]), bounds=(0, None), method="highs")
        common = {"eta": eta, "reference_feasible": reference["feasible"],
                  "reference_systems": reference["systems"],
                  "reference_feasible_vertices": reference["feasible_vertices"],
                  "numeric_solver_status": int(result.status),
                  "occupancy_states": len(problem["D"]), "occupancy_variables": len(problem["c"])}
        if not reference["feasible"]:
            assert result.status == 2
            records.append(common)
            continue
        assert result.success and result.status == 0
        y = [-F.from_float(float(v)) for v in result.eqlin.marginals]
        z = [max(F(0), -F.from_float(float(v))) for v in result.ineqlin.marginals]
        bound = dual_upper(problem, y, z, eta)
        perturbed = dual_upper(problem, [v-F(1,8) for v in y], z, eta)
        assert bound["upper"] >= reference["value"]
        assert bound["upper"] - reference["value"] < F(1, 10**7)
        assert perturbed["upper"] >= reference["value"]
        assert perturbed["uncorrected"] < reference["value"]
        replay = replay_numeric_policy(problem, result.x, budgets, eta)
        common.update(reference_value=reference["value"],
                      reference_support=reference["support"], reference_statistics=reference["statistics"],
                      exact_dual=bound, exact_dual_gap=bound["upper"]-reference["value"],
                      deliberately_invalid_dual=perturbed, numeric_policy_replay=replay)
        records.append(common)
        if best is None or reference["value"] > best:
            best, best_reference = reference["value"], reference
    assert best is not None and best >= budgets["J"]
    assert best_reference["statistics"]["J"] == best
    if name == "randomization_required":
        assert not deterministic and len(best_reference["support"]) > 1
    if name == "eta_feasibility_is_not_Lipschitz":
        assert [(r["eta"], r["reference_feasible"]) for r in records] == [(F(-1),False),(F(0),True),(F(1),False)]
    return {"name": name, "worlds": [w.__dict__ for w in worlds], "root_weights": weights,
            "unique_deterministic_policy_distributions": len(policies),
            "hard_budgets_and_parent": budgets, "loss_atoms": atoms,
            "best_feasible_deterministic_J": max((s["J"] for s in deterministic), default=None),
            "global_randomized_J": best, "global_minus_parent": best-budgets["J"],
            "chosen_support": best_reference["support"], "eta_records": records}


def serial(value):
    if isinstance(value, F):
        return {"exact": str(value), "display": float(value)}
    if isinstance(value, dict):
        return {str(k): serial(v) for k,v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(v) for v in value]
    return value


def main():
    started = time.process_time()
    rows = [run_case(*args) for args in fixtures()]
    feasible = [r for case in rows for r in case["eta_records"] if r["reference_feasible"]]
    record = {"schema":"hepta-constrained-pooled-ndu-qualification-v1", "completed":True,
              "scope":"six synthetic finite DAGs; no checkpoint or actual Hepta policy evaluation",
              "source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "eta_source_sha256":ETA_SHA, "alpha":ALPHA, "gamma":GAMMA, "lambda":LAMBDA,
              "cost_including_terminal":COST, "cases":rows,
              "reference_linear_systems":sum(r["reference_systems"] for c in rows for r in c["eta_records"]),
              "feasible_eta_problems":len(feasible),
              "exact_dual_gap_max":max(r["exact_dual_gap"] for r in feasible),
              "numeric_replay_fails_exact_budget":sum(not r["numeric_policy_replay"]["feasible_exact_replay"] for r in feasible),
              "invalid_uncorrected_dual_counterexamples":len(feasible),
              "numpy_version":np.__version__, "scipy_version":scipy.__version__,
              "new_Hepta_worlds":0,"new_checkpoint_forwards":0,"parameter_gradient_steps":0,
              "production_applied":False,"CPU_seconds":time.process_time()-started}
    output = HERE / "CONSTRAINED_NDU_QUALIFICATION.json"
    output.write_text(json.dumps(serial(record),indent=2,allow_nan=False)+"\n")
    print(json.dumps({"completed":True,"cases":len(rows),"feasible_eta_problems":len(feasible),
                      "reference_linear_systems":record["reference_linear_systems"],
                      "numeric_replay_fails_exact_budget":record["numeric_replay_fails_exact_budget"],
                      "CPU_seconds":record["CPU_seconds"],"sha256":hashlib.sha256(output.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
