"""Exact finite harmonic policy-improvement identities; no neural execution.

The model and every policy use one declared joint-action harmonic backup.
Synthetic rational fixtures check the policy difference using independent
backward values and forward divided-difference weights, including STOP.
"""

import argparse
from collections import defaultdict
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


HORIZON = 3
ROOT = (0, 0)
STATES = [(t, x) for t in range(HORIZON) for x in range(2)]


def model(index):
    rows = {}
    for t, x in STATES:
        rows[t, x] = {
            "instant": F(4 + (index + t + x) % 5, 10),
            "beta": F(4 + (index + 2 * t + x) % 4, 10),
            "stop": F(8 + (index + t + 3 * x) % 7, 10),
            "p": (
                F(1 + (index + t + 2 * x) % 6, 10),
                F(4 + (2 * index + 2 * t + x) % 6, 10),
            ),
        }
    terminal = {0: F(1), 1: F(14 + index % 7, 10)}
    return rows, terminal


def kernel(row, action):
    if action == "stop":
        return ()
    p = (1 - action) * row["p"][0] + action * row["p"][1]
    return ((0, 1 - p), (1, p))


def backup(rows, state, action, continuation):
    row = rows[state]
    if action == "stop":
        return row["stop"]
    q = sum(prob / continuation[state[0] + 1, x] for x, prob in kernel(row, action))
    return row["instant"] + row["beta"] / q


def evaluate(rows, terminal, policy):
    values = {(HORIZON, x): value for x, value in terminal.items()}
    for state in reversed(STATES):
        values[state] = backup(rows, state, policy[state], values)
    return values


def exact_optimum(rows, terminal):
    values = {(HORIZON, x): value for x, value in terminal.items()}
    policy = {}
    for state in reversed(STATES):
        choices = [
            (action, backup(rows, state, action, values))
            for action in ("stop", F(0), F(1))
        ]
        action, value = max(choices, key=lambda item: item[1])
        values[state], policy[state] = value, action
    return values, policy


def difference_certificate(rows, old, new, candidate):
    """Exact positive divided differences; separately propagate physical mass."""
    weights, physical = defaultdict(F), defaultdict(F)
    weights[ROOT] = physical[ROOT] = F(1)
    expanded = physical_sum = F(0)
    residuals, edges, state_checks = {}, [], 0
    for state in STATES:
        row, action = rows[state], candidate[state]
        residual = backup(rows, state, action, old) - old[state]
        residuals[state] = residual
        expanded += weights[state] * residual
        physical_sum += physical[state] * residual
        propagated = F(0)
        if action != "stop":
            law = kernel(row, action)
            q_old = sum(p / old[state[0] + 1, x] for x, p in law)
            q_new = sum(p / new[state[0] + 1, x] for x, p in law)
            for x, probability in law:
                following = (state[0] + 1, x)
                coefficient = (
                    row["beta"]
                    * probability
                    / (q_old * q_new * old[following] * new[following])
                )
                assert coefficient >= 0
                weights[following] += weights[state] * coefficient
                physical[following] += physical[state] * probability
                propagated += coefficient * (new[following] - old[following])
                edges.append(
                    {
                        "state": state,
                        "following": following,
                        "coefficient": coefficient,
                        "probability": probability,
                    }
                )
        assert new[state] - old[state] == residual + propagated
        state_checks += 1
    # Both policies have the same terminal law/payoff, so terminal differences vanish.
    assert all(new[HORIZON, x] == old[HORIZON, x] for x in range(2))
    assert expanded == new[ROOT] - old[ROOT]
    return {
        "root_difference": new[ROOT] - old[ROOT],
        "divided_difference_expansion": expanded,
        "wrong_physical_visitation_expansion": physical_sum,
        "state_identities": state_checks,
        "residuals": residuals,
        "edges": edges,
    }


def greedy(rows, values):
    return {
        state: max(
            ("stop", F(0), F(1)), key=lambda action: backup(rows, state, action, values)
        )
        for state in STATES
    }


def conservative(rows, values, previous, index):
    """Use valid critic value intervals, not gradients or empirical calibration."""
    factor = F(1001, 1000)
    approximate = {
        state: value * (factor if (state[0] + state[1] + index) % 2 else 1 / factor)
        for state, value in values.items()
    }
    policy, admitted, rows_checked = dict(previous), [], 0
    for state in STATES:
        row = rows[state]
        lower = {"stop": row["stop"]}
        for action in (F(0), F(1)):
            q_hat = sum(
                p / approximate[state[0] + 1, x] for x, p in kernel(row, action)
            )
            low = row["instant"] + row["beta"] / (factor * q_hat)
            high = row["instant"] + row["beta"] * factor / q_hat
            truth = backup(rows, state, action, values)
            assert low <= truth <= high
            lower[action] = low
            rows_checked += 1
        old_upper = factor * approximate[state]
        assert approximate[state] / factor <= values[state] <= old_upper
        best = max(lower, key=lower.get)
        if lower[best] >= old_upper:
            policy[state] = best
            admitted.append(state)
        assert backup(rows, state, policy[state], values) >= values[state]
    return policy, admitted, rows_checked


def encode(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(item) for item in value]
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    results, counters, counterexample = [], defaultdict(int), None
    for index in range(64):
        rows, terminal = model(index)
        original = {
            state: F(1 + (index + 2 * state[0] + state[1]) % 8, 10) for state in STATES
        }
        candidate = {
            state: (
                "stop"
                if (index + state[0] + state[1]) % 11 == 0
                else F(1 + (3 * index + state[0] + 3 * state[1]) % 8, 10)
            )
            for state in STATES
        }
        initial = evaluate(rows, terminal, original)
        changed = evaluate(rows, terminal, candidate)
        certificate = difference_certificate(rows, initial, changed, candidate)
        counters["exact_policy_difference_state_identities"] += certificate[
            "state_identities"
        ]
        if (
            certificate["root_difference"]
            != certificate["wrong_physical_visitation_expansion"]
        ):
            counters["physical_visitation_counterexamples"] += 1
            if counterexample is None:
                counterexample = {
                    "fixture": index,
                    "old_policy": original,
                    "candidate": candidate,
                    "old_values": initial,
                    "new_values": changed,
                    "certificate": certificate,
                }
        current, policy = initial, original
        iteration_values = [initial[ROOT]]
        for _ in range(HORIZON):
            policy = greedy(rows, current)
            improved = evaluate(rows, terminal, policy)
            proof = difference_certificate(rows, current, improved, policy)
            assert all(value >= 0 for value in proof["residuals"].values())
            assert all(improved[state] >= current[state] for state in current)
            counters["nonnegative_greedy_residuals"] += len(proof["residuals"])
            current = improved
            iteration_values.append(current[ROOT])
        optimum, _ = exact_optimum(rows, terminal)
        assert current == optimum
        counters["finite_horizon_policy_iteration_matches_Bellman"] += 1
        safe, admitted, checks = conservative(rows, initial, original, index)
        safe_values = evaluate(rows, terminal, safe)
        assert all(safe_values[state] >= initial[state] for state in initial)
        counters["critic_interval_action_bounds"] += checks
        counters["critic_interval_certified_changes"] += len(admitted)
        counters["critic_interval_policy_improvements"] += 1
        results.append(
            {
                "fixture": index,
                "initial_root": initial[ROOT],
                "candidate_root": changed[ROOT],
                "optimum_root": optimum[ROOT],
                "greedy_iteration_roots": iteration_values,
                "conservative_root": safe_values[ROOT],
                "conservative_changes": len(admitted),
            }
        )
    assert (
        counterexample is not None and counters["critic_interval_certified_changes"] > 0
    )
    report = {
        "schema": "hepta.harmonic-policy-improvement.exact-reference.v1",
        "status": "passed",
        "finite_rational_models": 64,
        "horizon": HORIZON,
        "counters": dict(counters),
        "fixtures": results,
        "ordinary_visitation_counterexample": counterexample,
        "neural_calls": 0,
        "random_draws": 0,
        "optimizer_updates": 0,
        "formal_TRAIN_DEV_TEST_used": False,
        "continuous_state_uniform_critic_certificate_claimed": False,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    destination = Path(args.output)
    with destination.open("x") as stream:
        json.dump(encode(report), stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(
        json.dumps(
            {
                "status": "passed",
                "source_sha256": report["source_sha256"],
                "result_sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
                "counters": dict(counters),
                "neural_calls": 0,
            }
        )
    )


if __name__ == "__main__":
    main()
