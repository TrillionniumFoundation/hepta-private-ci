"""Synthetic algebra checks for distributed fixed-basis cell learning.

This is not a Hepta checkpoint benchmark, a WSP-agent experiment, or a BP
comparison. It checks exact sufficient-statistic aggregation and exposes
coordinate/observability/evaluation failures under explicitly stated models.
"""
import json
import math
from pathlib import Path

import numpy as np


def statistics(x: np.ndarray, y: np.ndarray):
    return x.T @ x, y.T @ x


def ridge(s: np.ndarray, t: np.ndarray, lam: float):
    return np.linalg.solve(s + lam * np.eye(s.shape[0]), t.T).T


def recursive_ridge(x: np.ndarray, y: np.ndarray, lam: float):
    p = np.eye(x.shape[1]) / lam
    w = np.zeros((y.shape[1], x.shape[1]))
    for key, value in zip(x, y):
        z = p @ key
        denominator = 1.0 + key @ z
        w += np.outer(value - w @ key, z) / denominator
        p -= np.outer(z, z) / denominator
    return w


def same_task(seed: int):
    rng = np.random.default_rng(seed)
    d, outputs, clients, per_client, lam = 8, 3, 4, 48, 8.0
    true_w = rng.normal(size=(outputs, d))
    datasets = []
    for user in range(clients):
        scale = np.full(d, 0.1)
        scale[2 * user : 2 * user + 2] = 3.0
        x = rng.normal(size=(per_client, d)) * scale
        y = x @ true_w.T + 0.05 * rng.normal(size=(per_client, outputs))
        datasets.append((x, y))
    all_x = np.concatenate([x for x, _ in datasets])
    all_y = np.concatenate([y for _, y in datasets])
    s, t = statistics(all_x, all_y)
    central = ridge(s, t, lam)
    s_sum, t_sum = np.zeros_like(s), np.zeros_like(t)
    s_wrong, t_wrong = np.zeros_like(s), np.zeros_like(t)
    s_aligned, t_aligned = np.zeros_like(s), np.zeros_like(t)
    local_weights = []
    for x, y in datasets:
        su, tu = statistics(x, y)
        s_sum += su
        t_sum += tu
        local_weights.append(ridge(su, tu, lam / clients))
        rotation, _ = np.linalg.qr(rng.normal(size=(d, d)))
        # Column feature convention: phi_local = rotation @ phi_canonical.
        x_local = x @ rotation.T
        sl, tl = statistics(x_local, y)
        s_wrong += sl
        t_wrong += tl
        s_aligned += rotation.T @ sl @ rotation
        t_aligned += tl @ rotation
    aggregated = ridge(s_sum, t_sum, lam)
    aligned = ridge(s_aligned, t_aligned, lam)
    coordinate_wrong = ridge(s_wrong, t_wrong, lam)
    incremental = recursive_ridge(all_x, all_y, lam)
    averaged = np.mean(local_weights, axis=0)
    test_x = rng.normal(size=(512, d))
    test_y = test_x @ true_w.T
    mse = lambda w: float(np.mean((test_x @ w.T - test_y) ** 2))
    result = {
        "seed": seed,
        "aggregation_error_fro": float(np.linalg.norm(central - aggregated)),
        "coordinate_alignment_error_fro": float(np.linalg.norm(central - aligned)),
        "recursive_error_fro": float(np.linalg.norm(central - incremental)),
        "central_test_mse": mse(central),
        "naive_weight_average_test_mse": mse(averaged),
        "unaligned_statistics_test_mse": mse(coordinate_wrong),
    }
    for key in ("aggregation_error_fro", "coordinate_alignment_error_fro", "recursive_error_fro"):
        assert result[key] < 1e-10, result
    return result


def hidden_context(seed: int):
    rng = np.random.default_rng(seed)
    d, lam = 6, 1.0
    true_w = rng.normal(size=(1, d))
    x = rng.normal(size=(100, d))
    y = x @ true_w.T
    s, t = statistics(np.concatenate([x, x]), np.concatenate([y, -y]))
    pooled = ridge(s, t, lam)
    sp, tp = statistics(x, y)
    positive, negative = ridge(sp, tp, lam), ridge(sp, -tp, lam)
    test_x = rng.normal(size=(512, d))
    test_y = test_x @ true_w.T
    mse = lambda w, target: float(np.mean((test_x @ w.T - target) ** 2))
    return {
        "seed": seed,
        "pooled_without_context_mse": (mse(pooled, test_y) + mse(pooled, -test_y)) / 2,
        "routed_with_observed_context_mse": (mse(positive, test_y) + mse(negative, -test_y)) / 2,
        "pooled_weight_norm": float(np.linalg.norm(pooled)),
        "routed_arm_receives_extra_observable": "domain sign; intentional representation test",
    }


def protected_capacity(seed: int):
    rng = np.random.default_rng(seed)
    d, edits, outputs = 12, 6, 2
    orthogonal, _ = np.linalg.qr(rng.normal(size=(d, d)))
    keys = rng.normal(size=(d, edits))
    residual = rng.normal(size=(outputs, edits))
    rows = []
    for anchor_rank in (0, 3, 6, 9, 12):
        anchors = orthogonal[:, :anchor_rank]
        allowed = orthogonal[:, anchor_rank:]
        projected_keys = allowed.T @ keys
        b = residual @ np.linalg.pinv(projected_keys, rcond=1e-12)
        delta = b @ allowed.T
        edit_error = float(np.linalg.norm(delta @ keys - residual))
        preservation_error = float(np.linalg.norm(delta @ anchors))
        feasible = edit_error <= 1e-10 * max(1.0, np.linalg.norm(residual))
        expected_feasible = d - anchor_rank >= edits
        assert feasible == expected_feasible
        assert preservation_error < 1e-10
        rows.append({
            "anchor_rank": anchor_rank,
            "remaining_dimensions": d - anchor_rank,
            "edit_residual_fro": edit_error,
            "preservation_residual_fro": preservation_error,
            "exact_edit_feasible": bool(feasible),
        })
    return rows


def duplicated_episode_false_admission():
    # Exact enumeration, no Monte Carlo. Twenty independent zero-mean +/-1
    # episode differences, each copied 100 times; copies add no information.
    n, copies, alpha = 20, 100, 0.05
    def probability_using_count(claimed_n):
        threshold = math.sqrt(2 * math.log(1 / alpha) / claimed_n)
        probability = sum(
            math.comb(n, k) / 2**n
            for k in range(n + 1)
            if (2 * k - n) / n > threshold
        )
        return {"count_used": claimed_n, "threshold": threshold, "exact_null_false_admission_probability": probability}
    return {
        "independent_episodes": n,
        "copies_per_episode": copies,
        "nominal_alpha": alpha,
        "correct_episode_count": probability_using_count(n),
        "incorrect_row_count": probability_using_count(n * copies),
    }


def main():
    seeds = (7, 19, 31, 43, 61, 73, 89, 101, 113, 127)
    same = [same_task(seed) for seed in seeds]
    hidden = [hidden_context(seed) for seed in seeds]
    result = {
        "scope": "synthetic mathematical experiment; no Hepta checkpoint, production traffic, LLM editor, or BP baseline",
        "basis": "fixed, shared, finite-dimensional linear cell; lambda applied once globally",
        "numpy_version": np.__version__,
        "seeds": seeds,
        "same_task_dimensions": {"features": 8, "outputs": 3, "clients": 4, "samples_each": 48, "ridge_lambda": 8, "test_samples": 512},
        "same_task": same,
        "hidden_context": hidden,
        "protected_capacity": protected_capacity(901),
        "duplicate_evaluation": duplicated_episode_false_admission(),
        "summary": {
            "max_aggregation_error_fro": max(x["aggregation_error_fro"] for x in same),
            "max_coordinate_alignment_error_fro": max(x["coordinate_alignment_error_fro"] for x in same),
            "max_recursive_error_fro": max(x["recursive_error_fro"] for x in same),
            "mean_central_test_mse": float(np.mean([x["central_test_mse"] for x in same])),
            "mean_weight_average_test_mse": float(np.mean([x["naive_weight_average_test_mse"] for x in same])),
            "mean_unaligned_statistics_test_mse": float(np.mean([x["unaligned_statistics_test_mse"] for x in same])),
            "mean_hidden_context_pooled_mse": float(np.mean([x["pooled_without_context_mse"] for x in hidden])),
            "mean_observed_context_routed_mse": float(np.mean([x["routed_with_observed_context_mse"] for x in hidden])),
        },
        "assertions_passed": True,
    }
    destination = Path(__file__).with_name("wsp_federated_stat_experiment.json")
    destination.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"output": str(destination), "summary": result["summary"], "duplicate_evaluation": result["duplicate_evaluation"], "assertions_passed": True}, indent=2))


if __name__ == "__main__":
    main()
