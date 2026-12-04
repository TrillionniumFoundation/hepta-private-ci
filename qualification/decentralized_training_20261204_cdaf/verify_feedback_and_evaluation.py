#!/usr/bin/env python3
"""Exact mathematical fixtures, not model experiments or product tests."""

import hashlib
import itertools
import json
from fractions import Fraction as F
from pathlib import Path
from time import process_time_ns


def loop_matrix(a, b):
    return [[F(0), a], [b, F(0)]]


def matmul(a, b):
    return [[sum(x * y for x, y in zip(row, column)) for column in zip(*b)] for row in a]


def score(predictions, labels):
    return sum(int(a == b) for a, b in zip(predictions, labels))


def recover_labels(labels):
    n = len(labels)
    baseline = [0] * n
    initial_count = score(baseline, labels)
    recovered = []
    for j in range(n):
        predictions = baseline.copy()
        predictions[j] = 1
        recovered.append((score(predictions, labels) - initial_count + 1) // 2)
    return recovered, n + 1


def exact_crossing_probability(horizon, stake, threshold):
    # A state records positive outcomes and whether any earlier look crossed.
    state = {(0, False): F(1)}
    for n in range(1, horizon + 1):
        next_state = {}
        for (positives, crossed), probability in state.items():
            for outcome in (0, 1):
                new_positives = positives + outcome
                wealth = (1 + stake) ** new_positives * (1 - stake) ** (n - new_positives)
                key = (new_positives, crossed or wealth >= threshold)
                next_state[key] = next_state.get(key, F(0)) + probability / 2
        assert sum(next_state.values()) == 1
        state = next_state
    return sum(probability for (_, crossed), probability in state.items() if crossed)


def evaluate():
    checks = {}
    baseline, one, two, joint = F(4, 5), F(24, 25), F(24, 25), F(144, 125)
    checks["recurrent_baseline_stable"] = baseline < 1
    checks["each_separate_edge_edit_stable"] = one < 1 and two < 1
    checks["combined_disjoint_edge_edits_unstable"] = joint > 1
    matrices = [loop_matrix(F(2), F(2, 5)), loop_matrix(F(12, 5), F(2, 5)),
                loop_matrix(F(2), F(12, 25)), loop_matrix(F(12, 5), F(12, 25))]
    factors = [baseline, one, two, joint]
    checks["recurrent_square_identities"] = (
        all(matmul(a, a) == [[factor, F(0)], [F(0), factor]]
            for a, factor in zip(matrices, factors))
    )
    magnitudes = []
    for a, factor in zip(matrices, factors):
        state = [[F(1)], [F(1)]]
        for _ in range(40):
            state = matmul(a, state)
        assert state == [[factor ** 20], [factor ** 20]]
        magnitudes.append(format(float(state[0][0]), ".12g"))

    # For L=[[0,2],[2/5,0]], w=(9/4,1), q=9/10 gives Lw=(2,9/10)<=q*w.
    w, q = (F(9, 4), F(1)), F(9, 10)
    lw = (F(2) * w[1], F(2, 5) * w[0])
    checks["weighted_small_gain_witness"] = all(x <= q * y for x, y in zip(lw, w))
    d, initial = F(1, 100), F(1, 50)
    observed = initial
    bounds = []
    for t in range(21):
        bound = q ** t * initial + d * (1 - q ** t) / (1 - q)
        bounds.append(bound)
        assert observed == bound
        observed = q * observed + d
    checks["finite_horizon_envelope_exact"] = bounds[-1] < d / (1 - q)
    invariant = d / (1 - q)
    checks["asynchronous_invariant_update"] = q * invariant + d == invariant

    n, vectors = 8, 0
    for labels in itertools.product((0, 1), repeat=n):
        recovered, queries = recover_labels(labels)
        assert recovered == list(labels) and score(recovered, labels) == n
        assert queries == n + 1
        vectors += 1
    checks["aggregate_counts_recover_every_binary_holdout"] = vectors == 2 ** n

    alpha, attempts = F(1, 20), 100
    spent = sum(alpha / (k * (k + 1)) for k in range(1, attempts + 1))
    checks["attempt_error_budget_telescopes"] = spent == alpha * F(attempts, attempts + 1)
    checks["anytime_two_axis_budget_bounded"] = spent * spent / alpha < alpha
    stake, threshold, horizon = F(1, 2), F(20), 20
    crossing = exact_crossing_probability(horizon, stake, threshold)
    checks["null_betting_factor_has_unit_conditional_mean"] = ((1 + stake) + (1 - stake)) / 2 == 1
    checks["all_earlier_looks_counted_within_alpha"] = 0 < crossing <= alpha

    # Two one-hot action targets, unit SUM weights and a positive ridge prior.
    pooled = (F(100, 102), F(1, 102))
    assert tuple(102 * value for value in pooled) == (F(100), F(1))
    source_a_loss = (pooled[0] - 1) ** 2 + pooled[1] ** 2
    source_b_loss = pooled[0] ** 2 + (pooled[1] - 1) ** 2
    pooled_objective = 100 * source_a_loss + source_b_loss + sum(v * v for v in pooled)
    checks["same_pooled_onehot_objective_improves"] = pooled_objective == F(301, 102) < 101
    checks["minority_source_utility_worsens"] = source_b_loss == F(20201, 10404) > 1
    assert all(checks.values()), checks
    return {
        "schema": "feedback-adaptive-evaluation-math-v1",
        "evidence_class": "exact_mathematical_fixtures",
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "checks": checks,
        "recurrent_two_step_factors": {
            "baseline": baseline, "first_edit_only": one,
            "second_edit_only": two, "combined": joint,
        },
        "after_40_steps_from_unit_state_decimal_display": dict(zip(
            ("baseline", "first_edit_only", "second_edit_only", "combined"), magnitudes)),
        "small_gain_witness": {"w": w, "q": q, "delta_weighted_bound": d},
        "adaptive_holdout": {"n": n, "label_vectors_exhausted": vectors,
                             "queries_to_recover": n + 1, "additional_confirmation_queries": 1},
        "sequential_test": {"horizon": horizon, "stake": stake, "threshold": threshold,
                            "exact_crossing_probability": crossing, "alpha": alpha},
        "pooled_objective_vs_per_user_utility": {
            "source_rows": {"A": 100, "B": 1}, "ridge": 1,
            "parent": [0, 0], "pooled_optimum": pooled,
            "parent_pooled_objective": 101, "new_pooled_objective": pooled_objective,
            "old_source_b_loss": 1, "new_source_b_loss": source_b_loss,
            "new_source_a_loss": source_a_loss,
        },
        "limitations": [
            "No model, user trajectory, repository runtime, or production verifier is executed.",
            "Exact finite fixtures illustrate assumptions and do not prove learning utility or security.",
            "The aggregate-score construction assumes arbitrary predictions on distinct known inputs.",
            "The anytime guarantee needs the stated conditional null and cannot repair exposed holdout reuse.",
        ],
    }


if __name__ == "__main__":
    started = process_time_ns()
    result = evaluate()
    elapsed = process_time_ns() - started
    payload = (json.dumps(result, indent=2, sort_keys=True, default=str) + "\n").encode()
    output = Path(__file__).with_name("EXACT_RESULTS.json")
    output.write_bytes(payload)
    print(json.dumps({"checks": len(result["checks"]), "all_passed": True,
                      "evaluation_process_cpu_ns": elapsed,
                      "result_sha256": hashlib.sha256(payload).hexdigest(),
                      "timing_scope": "evaluate() only; not a training or end-to-end benchmark"}))
