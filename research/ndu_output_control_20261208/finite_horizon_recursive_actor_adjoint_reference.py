"""Exact finite-action recursive Bellman/adjoint interface, not a neural study.

Uses fixed positive running flow, a finite budget and explicit STOP boundary.
The fixed actor randomizes only continuation actions; STOP is a separately
defined policy boundary. A joint action/next-state kernel is evaluated before
one harmonic backup. Other randomization/information operators are contrasted
explicitly, never silently substituted.
"""

from collections import defaultdict
from functools import lru_cache
import argparse
import hashlib
import json
from pathlib import Path

import recursive_harmonic_two_step_reference_v2 as exact


ORACLE_SHA = "1069ccd4e7da8347ad8dfa51568753a24331af3449bd58fcfd0e97dc77a2dc67"
F, Dual, basis, add, scale = exact.F, exact.Dual, exact.basis, exact.add, exact.scale
ZERO, DIM = exact.ZERO, exact.DIM
HORIZON, INITIAL = 3, (0, 0, 3)
COST = {"light": 1, "deep": 2}


def terminal(state):
    _, quality, _ = state
    return Dual(1 + F(3, 4) * quality, basis(2, F(quality, 10)))


def stop_value(state):
    _, quality, _ = state
    return Dual(1 + F(1, 4) * quality, basis(2, F(quality, 30)))


def flow(state):
    t, _, budget = state
    return Dual(F(1, 2), basis(3, F(t + 1, 100))), Dual(F(1, 2), basis(4, F(budget + 1, 200)))


def feasible(state):
    return tuple(action for action, cost in COST.items() if cost <= state[2])


def transition(state, action):
    t, quality, budget = state
    if action not in feasible(state):
        raise ValueError("Pathwise budget mask excludes this action")
    p0 = {(0, "light"): F(1, 4), (0, "deep"): F(3, 4),
          (1, "light"): F(3, 4), (1, "deep"): F(4, 5)}[quality, action]
    p = Dual(p0, basis(0, F((t + 1) * (1 if action == "light" else 2), 200)))
    remaining = budget - COST[action]
    return (((t + 1, 0, remaining), 1 - p), ((t + 1, 1, remaining), p))


def actor(state):
    actions = feasible(state)
    if len(actions) == 1:
        return [(actions[0], Dual(F(1)))]
    if not actions:
        return []
    t, quality, _ = state
    probability = Dual(F(2, 5), basis(1, F(1 + (t + quality) % 2, 50)))
    return [("light", 1 - probability), ("deep", probability)]


def evaluate(policy=None):
    """Forward Dual evaluation; stores a graph for independent reverse adjoints."""
    records = {}

    @lru_cache(None)
    def visit(state):
        t, _, budget = state
        choice = policy.get(state) if policy is not None else None
        if t == HORIZON or budget == 0 or choice == "stop":
            value = terminal(state) if t == HORIZON else stop_value(state)
            records[state] = {"kind": "terminal" if t == HORIZON else "stop", "value": value}
            return value
        distribution = actor(state) if policy is None else [(choice, Dual(F(1)))]
        if any(action not in feasible(state) for action, _ in distribution):
            raise ValueError("Policy chooses an inadmissible action")
        edges, q = [], Dual(F(0))
        for action, weight in distribution:
            for following, probability in transition(state, action):
                joint = weight * probability
                q += joint / visit(following)
                edges.append((following, joint, action))
        instant, beta = flow(state)
        value = instant + beta / q
        records[state] = {"kind": "continue", "value": value, "q": q, "instant": instant,
                          "beta": beta, "edges": edges}
        return value

    return visit(INITIAL), records


def reverse_adjoint(records, use_physical_visitation=False):
    """Different computation from forward Dual: explicit positive adjoint weights."""
    adjoint = defaultdict(F)
    adjoint[INITIAL] = F(1)
    gradient, rows = ZERO, []
    for state in sorted(records):
        row, mass = records[state], adjoint[state]
        if row["kind"] != "continue":
            gradient = add(gradient, scale(mass, row["value"].grad))
            continue
        q, beta = row["q"].value, row["beta"].value
        kernel_gradient, row_sum = ZERO, F(0)
        for following, joint, _ in row["edges"]:
            value = records[following]["value"].value
            kernel_gradient = add(kernel_gradient, scale(1 / value, joint.grad))
            derivative = beta * joint.value / (q ** 2 * value ** 2)
            row_sum += derivative
            adjoint[following] += mass * (joint.value if use_physical_visitation else derivative)
        local = add(row["instant"].grad, scale(1 / q, row["beta"].grad))
        local = add(local, scale(-beta / q ** 2, kernel_gradient))
        gradient = add(gradient, scale(mass, local))
        rows.append({"state": state, "adjoint": mass, "propagation_row_sum": row_sum,
                     "physical_transition_row_sum": sum(edge[1].value for edge in row["edges"])})
    return gradient, rows


def bellman():
    """Pure feasible action choice plus STOP; no policy enumeration as novelty."""
    chosen, audit = {}, {}

    @lru_cache(None)
    def visit(state):
        if state[0] == HORIZON:
            return terminal(state)
        candidates = [("stop", stop_value(state))]
        for action in feasible(state):
            q = sum(probability / visit(following) for following, probability in transition(state, action))
            instant, beta = flow(state)
            candidates.append((action, instant + beta / q))
        best_value = max(value.value for _, value in candidates)
        active = [action for action, value in candidates if value.value == best_value]
        action, value = next((action, value) for action, value in candidates if action == active[0])
        chosen[state] = action
        lower = [candidate.value for _, candidate in candidates if candidate.value < best_value]
        audit[state] = {"chosen": action, "active_actions": active, "value": value,
                        "candidates": dict(candidates), "positive_gap": None if not lower else best_value - max(lower)}
        return value

    return visit(INITIAL), chosen, audit


def enumerate_physical_paths(records):
    leaves = []

    def visit(state, probability, path):
        row = records[state]
        if row["kind"] != "continue":
            leaves.append({"probability": probability, "terminal_state": state, "steps": path,
                           "boundary": row["kind"]})
            return
        for following, joint, action in row["edges"]:
            assert following[2] == state[2] - COST[action] >= 0
            assert following[0] == state[0] + 1 <= HORIZON
            visit(following, probability * joint.value, path + [action])

    visit(INITIAL, F(1), [])
    assert sum(row["probability"] for row in leaves) == 1
    assert all(sum(COST[a] for a in row["steps"]) <= INITIAL[2] for row in leaves)
    return {"paths": len(leaves), "total_probability": F(1),
            "maximum_steps": max(len(row["steps"]) for row in leaves),
            "maximum_cost": max(sum(COST[a] for a in row["steps"]) for row in leaves),
            "paths_stopping_before_horizon": sum(row["boundary"] == "stop" for row in leaves)}


def mixing_counterexample():
    p = Dual(F(1, 2), basis(1))
    # terminal payoffs 1 or 2; action-dependent conditional means 1 and 1/2.
    joint_kernel = F(1, 2) + F(1, 2) / (p + (1 - p) / 2)
    action_revealed_extra_ce = 1 / (p + (1 - p) / F(3, 2))
    average_action_utilities = p + (1 - p) * F(3, 2)
    assert [x.value for x in (joint_kernel, action_revealed_extra_ce, average_action_utilities)] == [F(7, 6), F(6, 5), F(5, 4)]
    assert [x.grad[1] for x in (joint_kernel, action_revealed_extra_ce, average_action_utilities)] == [-F(4, 9), -F(12, 25), -F(1, 2)]
    return {"declared_joint_kernel_backup": joint_kernel, "different_extra_action_information_CE": action_revealed_extra_ce,
            "different_expected_action_utility": average_action_utilities}


def tie_counterexample():
    p = Dual(F(7, 9), basis(0))
    action = F(1, 2) + F(1, 2) / (1 - p + p / F(7, 4))
    stop = Dual(F(5, 4))
    assert action.value == stop.value and action.grad[0] == F(27, 56) and stop.grad[0] == 0
    for delta in (-F(1, 1000), F(1, 1000)):
        changed = F(1, 2) + F(1, 2) / (1 - (p.value + delta) + (p.value + delta) / F(7, 4))
        assert (changed > stop.value) == (delta > 0)
    return {"value": action.value, "right_directional_derivative": F(27, 56),
            "left_directional_derivative": F(0), "ordinary_derivative_exists": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    require_source = hashlib.sha256(Path(exact.__file__).read_bytes()).hexdigest()
    if require_source != ORACLE_SHA:
        raise ValueError("Pinned exact-arithmetic dependency changed")
    actor_value, actor_records = evaluate()
    actor_adjoint, actor_rows = reverse_adjoint(actor_records)
    wrong_adjoint, _ = reverse_adjoint(actor_records, use_physical_visitation=True)
    assert actor_value.grad == actor_adjoint and actor_adjoint != wrong_adjoint
    assert actor_adjoint[1] != 0
    optimum, policy, audit = bellman()
    frozen_optimum, optimal_records = evaluate(policy)
    optimal_adjoint, optimal_rows = reverse_adjoint(optimal_records)
    assert optimum == frozen_optimum and optimum.grad == optimal_adjoint
    assert optimum.value >= actor_value.value
    assert all(len(row["active_actions"]) == 1 for row in audit.values())
    assert any(row["propagation_row_sum"] != 1 for row in actor_rows)
    assert optimal_adjoint[1] == 0  # envelope at the fixed unique deterministic optimum
    try:
        transition((0, 0, 1), "deep")
    except ValueError:
        invalid_budget_rejected = True
    else:
        raise AssertionError("Infeasible budget action was admitted")
    result = {"schema": "hepta.finite-horizon-recursive.actor-adjoint-reference.v1", "status": "passed",
              "neural_calls": 0, "random_draws": 0, "optimizer_updates": 0, "formal_TRAIN_DEV_TEST": False,
              "horizon": HORIZON, "initial_state": INITIAL, "action_costs": COST,
              "parameter_coordinates": ["controlled_transition_law", "continuation_actor", "terminal_and_stop_payoff",
                                        "positive_instant_flow", "positive_discount"],
              "fixed_actor_value": actor_value, "exact_recursive_adjoint": actor_adjoint,
              "wrong_physical_visitation_adjoint": wrong_adjoint, "actor_adjoint_rows": actor_rows,
              "optimal_value": optimum, "optimal_adjoint": optimal_adjoint, "optimal_adjoint_rows": optimal_rows,
              "bellman_policy": policy, "bellman_audit": audit,
              "unique_optimal_actions_envelope_valid_locally": True,
              "actor_paths": enumerate_physical_paths(actor_records),
              "optimal_paths": enumerate_physical_paths(optimal_records),
              "infeasible_action_rejected": invalid_budget_rejected,
              "policy_information_operator_counterexample": mixing_counterexample(),
              "optimal_action_tie_counterexample": tie_counterexample(),
              "foundation_model_global_optimality_or_actual_media_gain_claimed": False,
              "dependency_sha256": require_source,
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    path = Path(args.output)
    with path.open("x") as stream:
        json.dump(exact.encode(result), stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"status": "passed", "source_sha256": result["source_sha256"],
                      "result_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                      "fixed_actor_value": str(actor_value.value), "optimal_value": str(optimum.value),
                      "neural_calls": 0, "random_draws": 0, "optimizer_updates": 0}))


if __name__ == "__main__":
    main()
