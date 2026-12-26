"""Exact finite-DAG qualification of global pooled-CVaR eta optimization.

These are deliberately small synthetic arithmetic cases, not Hepta checkpoint
quality experiments. No model, private world, random tape or optimizer is used.
"""

import hashlib
import itertools
import json
import time
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path


ALPHA = F(19, 20)
GAMMA = F(1, 4)
LAMBDA = GAMMA / (1 - ALPHA)
COST = F(1, 100)


@dataclass(frozen=True)
class World:
    prior: F
    accuracy: F
    read_fee: F
    reset_fee: F
    horizon: int


def utility(reward, eta):
    return reward - LAMBDA * max(-reward - eta, F(0))


def merge_pmf(terms, add_call=0):
    result = {}
    for probability, pmf in terms:
        for (reward, calls), mass in pmf:
            key = reward, calls + add_call
            result[key] = result.get(key, F(0)) + probability * mass
    return tuple(sorted((key, p) for key, p in result.items() if p))


def terminal(p, fee, action):
    if action == "stop":
        return (((-fee, 1), F(1)),)
    win = p if action == "call" else 1 - p
    return merge_pmf([(win, (((1 - fee, 1), F(1)),)),
                      (1 - win, (((-1 - fee, 1), F(1)),))])


def successors(world, node, action):
    p, fee, remaining = node
    if remaining == 0:
        raise ValueError("no continuation at terminal horizon")
    if action == "reset":
        # A reset resamples the latent outcome from the prior. It does not
        # silently forget evidence about an unchanged latent variable.
        return ((F(1), (world.prior, fee + world.reset_fee, remaining - 1)),)
    accuracy = world.accuracy
    signal = p * accuracy + (1 - p) * (1 - accuracy)
    branches = []
    if signal:
        branches.append((signal, (p * accuracy / signal,
                                  fee + world.read_fee, remaining - 1)))
    if signal != 1:
        branches.append((1 - signal, (p * (1 - accuracy) / (1 - signal),
                                      fee + world.read_fee, remaining - 1)))
    return tuple(branches)


def policy_pmfs(world):
    """Enumerate every deterministic history-tree policy in a tiny world."""
    @lru_cache(None)
    def recurse(node):
        p, fee, remaining = node
        rows = [terminal(p, fee, a) for a in ("stop", "put", "call")]
        if remaining:
            for action in ("read", "reset"):
                branches = successors(world, node, action)
                child_menus = [recurse(child) for _, child in branches]
                for choices in itertools.product(*child_menus):
                    rows.append(merge_pmf([(branches[i][0], choices[i])
                                           for i in range(len(branches))], 1))
        return tuple(rows)
    return recurse((world.prior, F(0), world.horizon))


def value_at_eta(pmf, eta):
    return sum(prob * (utility(reward, eta) - COST * calls)
               for (reward, calls), prob in pmf) - GAMMA * eta


def loss_pmf(pmf):
    out = {}
    for (reward, _), mass in pmf:
        out[-reward] = out.get(-reward, F(0)) + mass
    return sorted(out.items())


def var_left(pmf):
    cumulative = F(0)
    for loss, mass in loss_pmf(pmf):
        cumulative += mass
        if cumulative >= ALPHA:
            return loss
    raise AssertionError("incomplete probability measure")


def objective(pmf):
    # Independent upper-tail integration, rather than minimizing the hinge
    # expression used by the DP and eta search below.
    left = 1 - ALPHA
    tail_sum = F(0)
    for loss, mass in reversed(loss_pmf(pmf)):
        take = min(left, mass)
        tail_sum += take * loss
        left -= take
        if not left:
            break
    assert not left
    mean = sum(reward * mass for (reward, _), mass in pmf)
    calls = sum(calls * mass for (_, calls), mass in pmf)
    return mean - GAMMA * tail_sum / (1 - ALPHA) - COST * calls


def dynamic_program(world, eta):
    visited = [0]

    @lru_cache(None)
    def solve(node):
        visited[0] += 1
        p, fee, remaining = node
        best_value = None
        best_pmf = None
        for action in ("stop", "put", "call"):
            pmf = terminal(p, fee, action)
            val = value_at_eta(pmf, eta) + GAMMA * eta
            if best_value is None or val > best_value:
                best_value, best_pmf = val, pmf
        if remaining:
            for action in ("read", "reset"):
                branches = successors(world, node, action)
                children = [(prob, solve(child)) for prob, child in branches]
                val = -COST + sum(prob * result[0] for prob, result in children)
                if val > best_value:
                    best_value = val
                    best_pmf = merge_pmf([(prob, result[1])
                                          for prob, result in children], 1)
        assert best_value == value_at_eta(best_pmf, eta) + GAMMA * eta
        return best_value, best_pmf

    value, pmf = solve((world.prior, F(0), world.horizon))
    return value - GAMMA * eta, pmf, visited[0]


def interval_upper(a, b, fa, fb):
    """Directed-Lipschitz envelope; exact rational arithmetic throughout."""
    if not a < b:
        raise ValueError("unordered interval")
    up = LAMBDA - GAMMA
    down = GAMMA
    if not -down * (b - a) <= fb - fa <= up * (b - a):
        raise ValueError("oracle values violate directed slope bounds")
    return (down * fa + up * fb + up * down * (b - a)) / LAMBDA


def adaptive_search(oracle, atoms, initial, tolerance):
    """Optimize a frozen finite atom set, with a bounded exact oracle budget."""
    if not atoms or tolerance < 0:
        raise ValueError("invalid support or tolerance")
    atoms = sorted(set(atoms))
    values = {}
    trace = []
    for eta in sorted(set([atoms[0], atoms[-1], initial])):
        if not atoms[0] <= eta <= atoms[-1]:
            raise ValueError("initial eta outside support")
        values[eta] = oracle(eta)
    while True:
        points = sorted(values)
        best = max(values.values())
        intervals = []
        for a, b in zip(points, points[1:]):
            interior = [x for x in atoms if a < x < b]
            ub = (interval_upper(a, b, values[a], values[b]) if interior
                  else max(values[a], values[b]))
            intervals.append((ub, a, b, interior))
        bound = max([best] + [v[0] for v in intervals])
        trace.append({"evaluations": len(values), "lower": str(best),
                      "upper": str(bound), "gap": str(bound - best)})
        if bound - best <= tolerance:
            return {"evaluations": len(values), "best": best, "upper": bound,
                    "eta": min(k for k, v in values.items() if v == best),
                    "trace": trace}
        eligible = [row for row in intervals if row[3] and row[0] > best]
        if not eligible:
            raise AssertionError("unresolved upper bound without an atom")
        _, a, b, inside = max(eligible, key=lambda x: (x[0], -x[1]))
        midpoint = (a + b) / 2
        eta = min(inside, key=lambda x: (abs(x - midpoint), x))
        assert eta not in values
        values[eta] = oracle(eta)
        assert len(values) <= len(atoms) + 1


def case_record(world):
    policies = policy_pmfs(world)
    assert all(sum(p for _, p in pmf) == 1 for pmf in policies)
    atoms = sorted({-reward for pmf in policies for (reward, _), p in pmf if p})
    best_j = max(objective(pmf) for pmf in policies)
    values = {}
    nodes = 0
    for eta in atoms:
        value, pmf, n = dynamic_program(world, eta)
        nodes += n
        assert value == max(value_at_eta(p, eta) for p in policies)
        assert objective(pmf) >= value
        values[eta] = value
    assert max(values.values()) == best_j
    parent = terminal(world.prior, F(0), "call" if world.prior >= F(1, 2) else "put")
    anchor = var_left(parent)
    anchor_value, anchor_policy, n = dynamic_program(world, anchor)
    nodes += n
    assert value_at_eta(parent, anchor) == objective(parent)
    assert objective(anchor_policy) >= anchor_value >= objective(parent)
    checks = 0
    for i, a in enumerate(atoms):
        for b in atoms[i + 1:]:
            upper = interval_upper(a, b, values[a], values[b])
            assert upper >= max(v for x, v in values.items() if a <= x <= b)
            checks += 1
    adaptive = adaptive_search(lambda e: dynamic_program(world, e)[0],
                               atoms, anchor, F(1, 1000))
    assert adaptive["best"] <= best_j <= adaptive["upper"]
    exact = adaptive_search(lambda e: dynamic_program(world, e)[0], atoms, anchor, F(0))
    assert exact["best"] == exact["upper"] == best_j
    return {"world": {k: str(v) for k, v in world.__dict__.items()},
            "enumerated_policies": len(policies), "loss_atoms": len(atoms),
            "exhaustive_DP_nodes": nodes, "directed_interval_checks": checks,
            "parent_J": str(objective(parent)), "anchor_eta": str(anchor),
            "fixed_eta_teacher_J": str(objective(anchor_policy)),
            "global_J": str(best_j), "global_minus_parent": str(best_j - objective(parent)),
            "adaptive_tolerance": "1/1000", "adaptive": serial(adaptive),
            "exact_search_evaluations": exact["evaluations"]}


def serial(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {k: serial(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(v) for v in value]
    return value


def pooled_record():
    worlds = [World(F(1, 2), F(4, 5), F(1, 10), F(1, 20), 1),
              World(F(3, 4), F(7, 10), F(1, 20), F(1, 10), 1)]
    menus = [policy_pmfs(w) for w in worlds]
    combined = [merge_pmf([(F(1, 2), a), (F(1, 2), b)])
                for a, b in itertools.product(*menus)]
    atoms = sorted({-reward for pmf in combined for (reward, _), p in pmf if p})
    best_joint = max(objective(pmf) for pmf in combined)
    best_common_eta = max(sum(dynamic_program(w, eta)[0] for w in worlds) / 2
                          for eta in atoms)
    assert best_common_eta == best_joint
    return {"worlds": 2, "joint_policies": len(combined), "loss_atoms": len(atoms),
            "global_pooled_J": str(best_joint), "common_eta_DP_matches_enumeration": True,
            "scope": "one shared eta for the pooled loss distribution"}


def normalization_record():
    checks = 0
    for p, fee, eta in itertools.product(
            [F(0), F(1, 10), F(1, 2), F(9, 10), F(1)],
            [F(0), F(1, 10), F(1), F(2)],
            [F(-1), F(0), F(1), F(2), F(3)]):
        stop = utility(-fee, eta)
        plus, minus = utility(1 - fee, eta), utility(-1 - fee, eta)
        amplitude = (plus - minus) / 2
        shift = stop - (plus + minus) / 2
        assert 1 <= amplitude <= 6
        assert 0 <= shift / amplitude <= F(5, 7)
        direct_call = (p * plus + (1 - p) * minus - COST - (stop - COST)) / amplitude
        assert direct_call == 2 * p - 1 - shift / amplitude
        # EV is a future value already accounting for future terminal calls.
        ev = F(1, 200)
        normalized = (-COST + ev - (stop - COST)) / amplitude
        assert normalized == (ev - stop) / amplitude
        ev_tilde = ev + COST
        assert normalized == (-COST + ev_tilde - stop) / amplitude
        checks += 1
    return {"exact_formula_cases": checks, "double_cost_counterexample": {
        "fee": "0", "eta": "1", "EVnext": "1/200", "A": "1",
        "correct_continuation_score": "1/200", "incorrect_extra_cost_score": "-1/200",
        "effect": "an extra current-cost subtraction changes the greedy decision"}}


def main():
    started = time.process_time()
    worlds = [World(F(1, 2), F(3, 4), F(1, 10), F(1, 20), 2),
              World(F(2, 5), F(9, 10), F(1, 20), F(1, 50), 2),
              World(F(3, 4), F(2, 3), F(1, 5), F(1, 10), 2),
              World(F(1, 10), F(4, 5), F(1, 20), F(1, 20), 2),
              World(F(1, 2), F(1), F(1, 50), F(1, 50), 2),
              World(F(1), F(1, 2), F(1, 5), F(1, 5), 2)]
    rows = [case_record(w) for w in worlds]
    record = {"schema": "finite-dag-pooled-ndu-eta-qualification-v1", "completed": True,
              "scope": "synthetic exact arithmetic, no author code or real checkpoint execution",
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "alpha": str(ALPHA), "gamma": str(GAMMA), "lambda": str(LAMBDA),
              "cost_per_decision_including_terminal": str(COST),
              "cases": rows, "pooled_case": pooled_record(),
              "normalization": normalization_record(), "entropy_calls": 0,
              "checkpoint_forwards": 0, "weight_updates": 0,
              "new_Hepta_worlds": 0, "CPU_seconds": time.process_time() - started}
    output = Path(__file__).with_name("ETA_GLOBAL_QUALIFICATION.json")
    output.write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps({"completed": True, "synthetic_cases": len(rows),
                      "policies": sum(row["enumerated_policies"] for row in rows),
                      "directed_interval_checks": sum(row["directed_interval_checks"] for row in rows),
                      "CPU_seconds": record["CPU_seconds"],
                      "result_sha256": hashlib.sha256(output.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
