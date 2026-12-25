"""Exact first-divergence attribution on fixed, saved finite-DAG values.

This module performs no neural forward, optimization or new world sampling.
Its two synthetic controls explicitly compute toy values to check the identity.
It is not a HIA implementation and is not a deployment/admission gate.
"""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

if not __debug__:
    raise RuntimeError("Exact control checks require normal Python assertion semantics")

def validate_graph(graph):
    n = len(graph)
    assert 0 < n <= 4096
    edges = 0
    for i, actions in enumerate(graph):
        assert actions
        for action, (reward, transitions) in actions.items():
            assert isinstance(action, int) and isinstance(reward, F)
            mass = F(0)
            for child, probability in transitions:
                assert isinstance(child, int) and i < child < n
                assert isinstance(probability, F) and probability >= 0
                mass += probability
                edges += 1
            assert mass <= 1
    assert edges <= 16384

def validate_saved(graph, policy, values):
    assert len(policy) == len(values) == len(graph)
    assert all(isinstance(value, F) for value in values)
    assert all(type(action) is int for action in policy)
    checked = 0
    for i, action in enumerate(policy):
        assert action in graph[i]
        reward, transitions = graph[i][action]
        rhs = reward + sum((p * values[j] for j, p in transitions), F(0))
        assert values[i] == rhs
        checked += 1
    return checked

def first_divergence(graph, left, right, left_values, right_values, root=0):
    """Consume saved values and propagate only shared-prefix probability mass."""
    validate_graph(graph)
    assert 0 <= root < len(graph)
    substitutions = validate_saved(graph, left, left_values)
    substitutions += validate_saved(graph, right, right_values)
    mass = [F(0) for _ in graph]
    mass[root] = F(1)
    frontier = []
    shared_terminal_mass = F(0)
    cemetery_mass = F(0)
    prefix_updates = 0
    for i in range(root, len(graph)):
        if mass[i] == 0:
            continue
        if left[i] != right[i]:
            delta = right_values[i] - left_values[i]
            frontier.append({
                "state": i, "left_action": left[i], "right_action": right[i],
                "first_hit_mass": mass[i], "continuation_value_delta": delta,
                "root_contribution": mass[i] * delta,
            })
            continue
        _, transitions = graph[i][left[i]]
        if not transitions:
            assert right_values[i] == left_values[i]
            shared_terminal_mass += mass[i]
            continue
        row_mass = sum((p for _, p in transitions), F(0))
        cemetery_mass += mass[i] * (1 - row_mass)
        for child, probability in transitions:
            if probability:
                mass[child] += mass[i] * probability
                prefix_updates += 1
    first_hit = sum((x["first_hit_mass"] for x in frontier), F(0))
    reconstructed = sum((x["root_contribution"] for x in frontier), F(0))
    original = right_values[root] - left_values[root]
    assert first_hit + shared_terminal_mass + cemetery_mass == 1
    assert reconstructed == original
    return {
        "root_delta": original, "reconstructed_delta": reconstructed,
        "frontier": frontier, "first_hit_mass": first_hit,
        "shared_terminal_mass": shared_terminal_mass, "cemetery_mass": cemetery_mass,
        "saved_bellman_substitutions": substitutions,
        "new_shared_prefix_mass_updates": prefix_updates,
        "new_policy_value_dp_in_attributor": 0,
        "new_neural_forward": 0, "new_optimizer": 0, "new_world_sampling": 0,
        "interpretation": "Fixed-policy value attribution; not unique weight causation.",
    }

def toy_backward_values(graph, policy):
    values = [F(0) for _ in graph]
    for i in reversed(range(len(graph))):
        reward, transitions = graph[i][policy[i]]
        values[i] = reward + sum((p * values[j] for j, p in transitions), F(0))
    return values

def toy_path_enumeration(graph, policy, state=0, mass=F(1)):
    reward, transitions = graph[state][policy[state]]
    total = mass * reward
    calls = 1
    for child, probability in transitions:
        subtotal, subcalls = toy_path_enumeration(graph, policy, child, mass * probability)
        total += subtotal
        calls += subcalls
    return total, calls

def encoded(value):
    if isinstance(value, F):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {key: encoded(v) for key, v in value.items()}
    if isinstance(value, list):
        return [encoded(v) for v in value]
    return value

def controls():
    # A reconvergent graph: shared-prefix flow to state 3 excludes paths
    # already stopped at the earlier divergent state 2.
    diamond = [
        {0: (F(0), [(1, F(1, 2)), (2, F(1, 2))])},
        {0: (F(-1, 10), [(3, F(1))])},
        {0: (F(0), [(3, F(1))]), 1: (F(0), [(4, F(1))])},
        {0: (F(1), []), 1: (F(-1), [])},
        {0: (F(3), [])},
    ]
    # Subprobability mass is an explicit common zero-valued cemetery.
    killed = [
        {0: (F(0), [(1, F(1, 3)), (2, F(1, 2))])},
        {0: (F(2), []), 1: (F(3), [])},
        {0: (F(-2, 5), [(3, F(1, 4))])},
        {0: (F(-1), []), 1: (F(1), [])},
    ]
    cases = [
        ("reconvergence_and_cancellation", diamond, [0, 0, 0, 0, 0], [0, 0, 1, 1, 0],
         F(0), [(2, F(1, 2), F(1)), (3, F(1, 2), F(-1))]),
        ("subprobability_prefix", killed, [0, 0, 0, 0], [0, 1, 0, 1],
         F(7, 12), [(1, F(1, 3), F(1, 3)), (3, F(1, 8), F(1, 4))]),
    ]
    rows = []
    path_calls = 0
    for name, graph, left, right, expected, expected_frontier in cases:
        validate_graph(graph)
        lv = toy_backward_values(graph, left)
        rv = toy_backward_values(graph, right)
        lpath, lc = toy_path_enumeration(graph, left)
        rpath, rc = toy_path_enumeration(graph, right)
        path_calls += lc + rc
        assert (lpath, rpath) == (lv[0], rv[0])
        result = first_divergence(graph, left, right, lv, rv)
        assert result["root_delta"] == expected
        assert [(x["state"], x["first_hit_mass"], x["root_contribution"])
                for x in result["frontier"]] == expected_frontier
        rows.append({"name": name, "left_root": lv[0], "right_root": rv[0], **result})
    return {
        "schema": "hepta.saved-policy-first-divergence.synthetic-controls.v1",
        "status": "PASS_TWO_EXACT_SYNTHETIC_CONTROLS",
        "cases": rows,
        "counts": {"synthetic_cases": 2, "toy_backward_value_dp": 4,
                   "toy_path_enumeration_roots": 4, "toy_path_recursive_calls": path_calls,
                   "actual_checkpoint_reads": 0, "actual_model_forwards": 0,
                   "actual_policy_value_dp": 0, "new_world_sampling": 0, "entropy": 0},
        "scope": "Fixed designed mathematical controls only; no new Hepta quality evidence.",
    }

if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    a = p.parse_args()
    target = Path(a.out)
    result = controls()
    result["source_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    raw = (json.dumps(encoded(result), sort_keys=True, indent=2) + "\n").encode()
    with target.open("xb") as f:
        f.write(raw)
        f.flush()
        __import__("os").fsync(f.fileno())
    print(json.dumps({"status": result["status"], "bytes": len(raw),
                      "sha256": hashlib.sha256(raw).hexdigest(), "counts": result["counts"]}, sort_keys=True))

