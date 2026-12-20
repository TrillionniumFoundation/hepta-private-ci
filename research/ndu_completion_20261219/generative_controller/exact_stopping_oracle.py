"""Exact finite-model check: Bellman stopping versus complete policy enumeration."""
from fractions import Fraction as F
from itertools import product
import random
from pathlib import Path

from freeze_decisions import sha, write


def make_world(rng):
    stop = [[F(rng.randint(1, 8), 8) for _ in range(2)] for _ in range(3)]
    kernels = {}
    for time, state, action in product(range(2), range(2), (1, 2)):
        p = F(rng.randint(0, 4), 4)
        kernels[time, state, action] = [(p, 0, F(rng.randint(4, 8), 4)),
                                        (1-p, 1, F(rng.randint(4, 8), 4))]
    return stop, kernels


def backward(stop, kernels):
    values = list(stop[2])
    decisions = {}
    for time in (1, 0):
        updated = []
        for state in range(2):
            candidates = [stop[time][state]]
            for action in (1, 2):
                candidates.append(sum(p*factor*values[next_state] for p, next_state, factor in kernels[time, state, action]))
            best = min(range(3), key=lambda a: (candidates[a], a))
            decisions[time, state] = best
            updated.append(candidates[best])
        values = updated
    return values[0], decisions


def enumerated_value(stop, kernels, choices):
    """Expand each path; no reuse of the backward value array."""
    first, left, right = choices
    if first == 0:
        return stop[0][0]
    total = F(0)
    for probability, state, factor in kernels[0, 0, first]:
        action = left if state == 0 else right
        if action == 0:
            total += probability*factor*stop[1][state]
        else:
            for chance, last, following_factor in kernels[1, state, action]:
                total += probability*chance*factor*following_factor*stop[2][last]
    return total


def verify():
    rng = random.Random(20261219)
    comparisons = 0
    examples = []
    selected_stop = 0
    for world in range(256):
        stop, kernels = make_world(rng)
        value, policy = backward(stop, kernels)
        enumerated = [(enumerated_value(stop, kernels, choices), choices) for choices in product(range(3), repeat=3)]
        reference, _ = min(enumerated)
        assert value == reference
        selected = (policy[0, 0], policy[1, 0], policy[1, 1])
        assert enumerated_value(stop, kernels, selected) == value
        for candidate, _ in enumerated:
            assert value <= candidate
            comparisons += 1
        selected_stop += selected[0] == 0
        if world < 8:
            examples.append({"world": world, "optimal_exponential_moment": str(value), "policy": list(selected)})
    # Both hidden states have the same public observation. A policy cannot route on the hidden label.
    hidden_actions = ((F(1, 4), F(1)), (F(1), F(1, 4)))
    admissible = min(sum(action)/2 for action in hidden_actions)
    illegal_peeking = sum(min(action[h] for action in hidden_actions) for h in range(2))/2
    assert admissible == F(5, 8) and illegal_peeking == F(1, 4)
    # A random action mixture cannot beat its best exponential moment without another constraint.
    mixtures = 0
    for a, b, weight in product((F(1, 4), F(5, 8), F(1)), repeat=3):
        assert weight*a+(1-weight)*b >= min(a, b)
        mixtures += 1
    return {"schema": "hepta.ndu.exact-stopping-oracle.v1", "passed": True,
            "worlds": 256, "policies_per_world": 27, "policy_comparisons": comparisons,
            "bellman_minimum_equalities": 256, "selected_policy_equalities": 256,
            "worlds_where_initial_stop_selected": selected_stop, "randomization_checks": mixtures,
            "hidden_state_case": {"admissible_moment": str(admissible), "illegal_peeking_moment": str(illegal_peeking)},
            "arithmetic": "exact Fraction transition probabilities, exponential reward factors and cost factors",
            "claim": "finite-model verification only, no decoder transition or semantic quality calibration",
            "real_model_calls": 0, "examples": examples, "source_sha256": sha(Path(__file__).read_bytes())}


if __name__ == "__main__":
    result = verify()
    write(Path(__file__).with_name("exact_stopping_oracle_results.json"), result)
    print({key: result[key] for key in ("passed", "worlds", "policy_comparisons", "hidden_state_case")})
