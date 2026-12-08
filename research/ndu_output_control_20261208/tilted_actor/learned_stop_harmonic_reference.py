"""Exact learned-STOP lifting in a positive harmonic actor subproblem.

All arithmetic and policy enumeration are rational. This is not a native
neural experiment. A STOP payoff must exceed the common instantaneous flow.
"""

import argparse
from fractions import Fraction as F
import hashlib
from itertools import product
import json
from pathlib import Path

from tilted_actor_path_reference import Dual, ZERO, exact_text, plus, scale


H = 3


def fixture(index):
    rows = {}
    for t in range(H):
        for x in (0, 1):
            instant = F(2 + (index + t + x) % 4, 10)
            rows[t, x] = {
                "i": instant,
                "beta": 1 - instant,
                "stop": F(10 + (index + 2 * t + x) % 11, 10),
                "policy": (
                    Dual(F(2 + (index + t) % 2, 10), (F(1), F(0))),
                    Dual(F(5 + (index + x) % 3, 20), (F(0), F(1))),
                ),
                "high": (
                    F(1 + (index + t + x) % 7, 10),
                    F(3 + (index + 2 * t + x) % 6, 10),
                ),
            }
    return rows, {(H, x): F(11 + (index + 4 * x) % 9, 10) for x in (0, 1)}


def policy(row):
    p, q = row["policy"]
    return (1 - p - q, p, q)


def edges(state, row, values):
    weights = policy(row)
    lifted = (row["stop"] - row["i"]) / row["beta"]
    assert lifted > 0
    yield (0, None), weights[0], Dual(lifted), None
    for action in (1, 2):
        for x in (0, 1):
            k = row["high"][action - 1] if x else 1 - row["high"][action - 1]
            child = (state[0] + 1, x)
            yield (action, x), weights[action] * k, values[child], child


def values_and_rows(rows, terminal):
    values = {s: Dual(v) for s, v in terminal.items()}
    auxiliary = {}
    for s in reversed(list(rows)):
        row = rows[s]
        candidates = list(edges(s, row, values))
        q = sum(
            (weight / continuation for _, weight, continuation, _ in candidates),
            Dual(F(0)),
        )
        values[s] = row["i"] + row["beta"] / q
        kappa = row["beta"] / (row["beta"] + row["i"] * q.value)
        auxiliary[s] = {
            edge: (
                kappa * weight.value / (q.value * continuation.value),
                scale(1 / weight.value, weight.gradient),
                child,
                continuation.value,
            )
            for edge, weight, continuation, child in candidates
        }
        assert sum(record[0] for record in auxiliary[s].values()) == kappa
        assert F(1) <= values[s].value <= F(2)
    return values, auxiliary


def auxiliary_mean(rows, kernels):
    result = {(H, x): ZERO for x in (0, 1)}
    for s in reversed(list(rows)):
        result[s] = ZERO
        for probability, score, child, _ in kernels[s].values():
            downstream = ZERO if child is None else result[child]
            result[s] = plus(
                result[s], scale(probability, plus(scale(F(-1), score), downstream))
            )
    return result[0, 0]


def capped_rows(rows, values, auxiliary, cap):
    capped, checks = {}, 0
    for s, row in rows.items():
        candidates = list(edges(s, row, values))
        # Every continuation, including the lifted STOP payoff, lies in [1,3].
        assert all(F(1) <= c.value <= F(3) for _, _, c, _ in candidates)
        a = row["beta"] / (row["beta"] + row["i"])
        race, live, killed, calls = F(1), F(0), F(0), F(0)
        accepted = {edge: F(0) for edge, _, _, _ in candidates}
        for _ in range(cap):
            calls += race + live
            before_race, before_live = (1 - a) * race, live + a * race
            race, live = F(0), F(0)
            for edge, weight, continuation, _ in candidates:
                yes = 1 / continuation.value
                killed += before_race * weight.value * yes
                accepted[edge] += before_live * weight.value * yes
                race += before_race * weight.value * (1 - yes)
                live += before_live * weight.value * (1 - yes)
        killed += race + live
        q = sum(weight.value / c.value for _, weight, c, _ in candidates)
        kappa = sum(record[0] for record in auxiliary[s].values())
        d, b = 1 - q, 1 - a
        c_cap = kappa - d**cap + (1 - kappa) * (b * d) ** cap
        assert sum(accepted.values()) == c_cap and killed + c_cap == 1
        assert calls == (1 - d**cap) / q <= min(F(cap), F(3))
        assert kappa - c_cap <= F(2, 3) ** cap
        capped[s] = {}
        for edge, original in auxiliary[s].items():
            probability, score, child, continuation = original
            assert accepted[edge] == probability * c_cap / kappa
            capped[s][edge] = (accepted[edge], score, child, continuation)
        checks += 1
    return capped, checks


def pure_value(rows, terminal, selected=None):
    values, winners = dict(terminal), {}
    for s in reversed(list(rows)):
        row = rows[s]
        candidates = [row["stop"]]
        for high in row["high"]:
            q = (1 - high) / values[s[0] + 1, 0] + high / values[s[0] + 1, 1]
            candidates.append(row["i"] + row["beta"] / q)
        chosen = (
            max(range(3), key=lambda j: candidates[j])
            if selected is None
            else selected[s]
        )
        values[s], winners[s] = candidates[chosen], chosen
        lifted_candidates = [(row["stop"] - row["i"]) / row["beta"]]
        lifted_candidates += [
            (value - row["i"]) / row["beta"] for value in candidates[1:]
        ]
        assert row["i"] + row["beta"] * lifted_candidates[chosen] == candidates[chosen]
    return values[0, 0], winners


def run_reference():
    records, enumerated, row_checks = [], 0, 0
    for index in range(16):
        rows, terminal = fixture(index)
        values, auxiliary = values_and_rows(rows, terminal)
        exact = scale(1 / values[0, 0].value, values[0, 0].gradient)
        assert auxiliary_mean(rows, auxiliary) == exact
        bellman, winners = pure_value(rows, terminal)
        all_pure = []
        for choices in product(range(3), repeat=len(rows)):
            value, _ = pure_value(rows, terminal, dict(zip(rows, choices, strict=True)))
            all_pure.append(value)
            enumerated += 1
        assert max(all_pure) == bellman and values[0, 0].value <= bellman
        capped = []
        for cap in (1, 2, 4, 8):
            kernels, count = capped_rows(rows, values, auxiliary, cap)
            row_checks += count
            gradient = auxiliary_mean(rows, kernels)
            capped.append(
                {
                    "cap": cap,
                    "gradient": list(map(exact_text, gradient)),
                    "bias_L1": exact_text(
                        sum(abs(a - b) for a, b in zip(gradient, exact, strict=True))
                    ),
                    "per_row_TV_bound": exact_text(F(2, 3) ** cap),
                    "hard_proposal_limit": H * cap,
                }
            )
        records.append(
            {
                "model": index,
                "mixed_value": exact_text(values[0, 0].value),
                "mixed_log_gradient": list(map(exact_text, exact)),
                "bellman_value": exact_text(bellman),
                "root_optimal_action": winners[0, 0],
                "capped": capped,
            }
        )
    # A missing STOP-unit transform can change the optimal decision itself.
    correct_stop, continue_value = F(8, 5), F(3, 2)
    wrong_stop = F(1, 2) + F(1, 2) * correct_stop
    assert correct_stop > continue_value > wrong_stop
    return {
        "schema": "hepta.harmonic-actor.learned-stop-lift.exact-reference.v1",
        "status": "passed",
        "models": records,
        "counts": {
            "finite_models": 16,
            "actor_directions": 2,
            "pure_policies_exhaustively_evaluated": enumerated,
            "capped_phase_row_enumerations": row_checks,
        },
        "unit_mismatch_counterexample": {
            "correct_stop": str(correct_stop),
            "continue": str(continue_value),
            "wrong_untransformed_stop": str(wrong_stop),
        },
        "scope": {
            "neural_calls": 0,
            "random_draws": 0,
            "optimizer_updates": 0,
            "common_action_independent_flow_and_beta": True,
            "stop_payoff_exceeds_flow_required": True,
            "random_delivery_payoff_or_latent_target_qualification": False,
            "discrete_policy_lottery_is_not_simultaneous_resource_allocation": True,
            "reference_dependency_sha256": hashlib.sha256(
                Path(__file__).with_name("tilted_actor_path_reference.py").read_bytes()
            ).hexdigest(),
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = run_reference()
    with args.output.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(
        json.dumps(
            {
                "status": result["status"],
                "counts": result["counts"],
                "result_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
            }
        )
    )
