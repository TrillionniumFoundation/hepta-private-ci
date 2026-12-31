"""Independent float64 controls for analytic, fixed-feature Cell readouts.

This is a mathematical reference experiment, not a new learning algorithm,
an end-to-end Hepta integration test, or a foundation-model capability test.
It checks ordinary weighted ridge / recursive least squares identities,
statistics aggregation, finite-subspace preservation, and representation limits.
Run: python3 cell_editing_math_controls.py --output RESULT.json --seeds 32
Only NumPy and the Python standard library are required.
"""

import argparse
import json
import platform
import time
from pathlib import Path

import numpy as np


def statistics(x: np.ndarray, y: np.ndarray, weight: np.ndarray):
    """Rows are samples; return prior-free Gram and RHS statistics."""
    return x.T @ (weight[:, None] * x), y.T @ (weight[:, None] * x)


def solve(gram, rhs, prior, regularization):
    a = gram + regularization * np.eye(gram.shape[0])
    b = rhs + regularization * prior
    return np.linalg.solve(a, b.T).T


def recursive(x, y, weight, prior, regularization, order):
    w = prior.copy()
    p = np.eye(x.shape[1]) / regularization
    for i in order:
        q = p @ x[i]
        denominator = 1.0 / weight[i] + x[i] @ q
        gain = q / denominator
        w += np.outer(y[i] - w @ x[i], gain)
        p -= np.outer(q, q) / denominator
        p = (p + p.T) / 2.0
    return w, p


def objective(w, x, y, weight, prior, regularization):
    return float(np.sum(weight[:, None] * (x @ w.T - y) ** 2)
                 + regularization * np.sum((w - prior) ** 2))


def distributed_control(seed: int, mode: str):
    rng = np.random.default_rng(seed)
    dimensions, outputs, clients = 24, 3, 6
    regularization = 0.1
    truth = rng.normal(size=(outputs, dimensions)) / np.sqrt(dimensions)
    prior = np.zeros_like(truth)
    shards = []
    for client in range(clients):
        count = 32 * (client + 1)
        x = rng.normal(size=(count, dimensions))
        if mode == "disjoint_feature_support":
            mask = np.zeros(dimensions)
            mask[client * 4 : (client + 1) * 4] = 1.0
            x *= mask
        y = x @ truth.T + 0.01 * rng.normal(size=(count, outputs))
        weight = rng.uniform(0.5, 1.5, size=count)
        shards.append((x, y, weight))
    x = np.concatenate([s[0] for s in shards])
    y = np.concatenate([s[1] for s in shards])
    weight = np.concatenate([s[2] for s in shards])
    all_gram, all_rhs = statistics(x, y, weight)
    central = solve(all_gram, all_rhs, prior, regularization)
    shard_statistics = [statistics(*s) for s in shards]
    merged_gram = sum(s[0] for s in shard_statistics)
    merged_rhs = sum(s[1] for s in shard_statistics)
    merged = solve(merged_gram, merged_rhs, prior, regularization)
    stream, inverse = recursive(x, y, weight, prior, regularization,
                                rng.permutation(len(x)))
    local = [solve(g, b, prior, regularization) for g, b in shard_statistics]
    uniform_average = np.mean(local, axis=0)
    count_average = np.average(local, axis=0,
                               weights=[len(s[0]) for s in shards])
    test_x = rng.normal(size=(2048, dimensions))
    test_y = test_x @ truth.T
    mse = lambda w: float(np.mean((test_x @ w.T - test_y) ** 2))
    normal_matrix = all_gram + regularization * np.eye(dimensions)
    normal_rhs = all_rhs + regularization * prior
    return {
        "seed": seed, "mode": mode, "samples": len(x),
        "dimensions": dimensions, "outputs": outputs, "clients": clients,
        "merged_vs_central_max_abs": float(np.max(np.abs(merged - central))),
        "recursive_vs_central_max_abs": float(np.max(np.abs(stream - central))),
        "inverse_identity_max_abs": float(np.max(np.abs(inverse @ normal_matrix
                                                         - np.eye(dimensions)))),
        "normal_equation_max_abs": float(np.max(np.abs(central @ normal_matrix
                                                      - normal_rhs))),
        "central_objective": objective(central, x, y, weight, prior, regularization),
        "recursive_objective": objective(stream, x, y, weight, prior, regularization),
        "central_test_mse": mse(central),
        "uniform_local_weight_average_test_mse": mse(uniform_average),
        "sample_count_local_weight_average_test_mse": mse(count_average),
    }


def protection_controls():
    rng = np.random.default_rng(91029)
    dimensions, outputs, new_count = 16, 3, 6
    orthogonal, _ = np.linalg.qr(rng.normal(size=(dimensions, dimensions)))
    new_keys = rng.normal(size=(dimensions, new_count))
    target_residual = rng.normal(size=(outputs, new_count))
    ridge = 1e-10
    result = []
    for protected_rank in [0, 4, 8, 12, 16]:
        protected_keys = orthogonal[:, :protected_rank]
        null_basis = orthogonal[:, protected_rank:]
        reduced_keys = null_basis.T @ new_keys
        if null_basis.shape[1]:
            z = np.linalg.solve(reduced_keys @ reduced_keys.T
                                + ridge * np.eye(null_basis.shape[1]),
                                (target_residual @ reduced_keys.T).T).T
            delta = z @ null_basis.T
        else:
            delta = np.zeros((outputs, dimensions))
        preservation = delta @ protected_keys
        residual = delta @ new_keys - target_residual
        result.append({
            "protected_rank": protected_rank,
            "remaining_dimensions": dimensions - protected_rank,
            "projected_new_key_rank": int(np.linalg.matrix_rank(reduced_keys))
                if reduced_keys.size else 0,
            "protected_max_abs_change": float(np.max(np.abs(preservation)))
                if preservation.size else 0.0,
            "relative_edit_residual_frobenius": float(np.linalg.norm(residual)
                                                     / np.linalg.norm(target_residual)),
            "delta_norm_frobenius": float(np.linalg.norm(delta)),
        })
    protected_keys = orthogonal[:, :8]
    null_basis = orthogonal[:, 8:]
    conflicting_keys = protected_keys[:, :3]
    return {
        "capacity_sweep": result,
        "conflicting_new_keys_in_protected_span_projected_norm":
            float(np.linalg.norm(null_basis.T @ conflicting_keys)),
        "scope": "Preservation is exact algebraically only for the supplied fixed keys; "
                 "it is not a claim about every prompt or future representation drift.",
    }


def representation_control():
    raw = np.array([[-1., -1.], [-1., 1.], [1., -1.], [1., 1.]])
    y = (raw[:, 0] * raw[:, 1])[:, None]
    narrow = np.column_stack([np.ones(4), raw])
    expanded = np.column_stack([narrow, raw[:, 0] * raw[:, 1]])
    result = {}
    for name, x in [("affine_only", narrow), ("with_product_feature", expanded)]:
        g, b = statistics(x, y, np.ones(4))
        w = solve(g, b, np.zeros((1, x.shape[1])), 1e-8)
        result[name + "_mse"] = float(np.mean((x @ w.T - y) ** 2))
    result["scope"] = ("All four equiprobable XOR-sign inputs form an exact expressivity "
                       "counterexample, not a held-out generalization benchmark.")
    return result


def scalar_merge_counterexample():
    # Two clients, a common zero prior, lambda=1, x=[1,10], target=[1,0].
    gram = [1.0, 100.0]
    rhs = [1.0, 0.0]
    local = [b / (1.0 + g) for g, b in zip(gram, rhs)]
    return {
        "local_weights": local,
        "correct_prior_once": sum(rhs) / (1.0 + sum(gram)),
        "uniform_weight_average": sum(local) / 2.0,
        "naive_delta_sum": sum(local),
        "incorrect_prior_counted_twice": sum(rhs) / (2.0 + sum(gram)),
    }


def missing_target_energy_control():
    x = np.ones((2, 1))
    y_zero = np.zeros((2, 1))
    y_residual = np.array([[1.0], [-1.0]])
    g0, b0 = statistics(x, y_zero, np.ones(2))
    g1, b1 = statistics(x, y_residual, np.ones(2))
    return {
        "same_gram": bool(np.array_equal(g0, g1)),
        "same_rhs": bool(np.array_equal(b0, b1)),
        "zero_target_energy": float(np.sum(y_zero ** 2)),
        "residual_target_energy": float(np.sum(y_residual ** 2)),
        "scope": "Gram and RHS determine an optimizer but do not determine "
                 "absolute quadratic loss without target energy or QR residual.",
    }


def summarize(rows):
    keys = [k for k, v in rows[0].items() if isinstance(v, float)]
    return {key: {"mean": float(np.mean([r[key] for r in rows])),
                  "min": float(np.min([r[key] for r in rows])),
                  "max": float(np.max([r[key] for r in rows]))}
            for key in keys}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seeds", type=int, default=32)
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("--seeds must be positive")
    started = time.perf_counter()
    controls = {}
    for mode in ["iid", "disjoint_feature_support"]:
        rows = [distributed_control(seed, mode) for seed in range(args.seeds)]
        controls[mode] = {"summary": summarize(rows), "runs": rows}
    protection = protection_controls()
    representation = representation_control()
    energy = missing_target_energy_control()
    checks = {
        "statistics_merge_agrees_with_batch_under_1e-10": all(
            r["merged_vs_central_max_abs"] < 1e-10
            for group in controls.values() for r in group["runs"]),
        "recursive_solver_agrees_with_batch_under_1e-9": all(
            r["recursive_vs_central_max_abs"] < 1e-9
            for group in controls.values() for r in group["runs"]),
        "protected_fixed_keys_preserved_under_1e-10": all(
            r["protected_max_abs_change"] < 1e-10
            for r in protection["capacity_sweep"]),
        "fully_protected_span_prevents_nonzero_update":
            protection["capacity_sweep"][-1]["delta_norm_frobenius"] == 0.0,
        "affine_readout_cannot_fit_xor_sign":
            abs(representation["affine_only_mse"] - 1.0) < 1e-12,
        "feature_expansion_can_fit_xor_sign":
            representation["with_product_feature_mse"] < 1e-12,
        "same_gram_rhs_can_have_different_absolute_loss":
            energy["same_gram"] and energy["same_rhs"]
            and energy["zero_target_energy"] != energy["residual_target_energy"],
    }
    result = {
        "schema": "hepta_analytic_cell_float_reference_controls_v1",
        "status": "passed" if all(checks.values()) else "failed",
        "scope": "Independent float64 mathematical oracle for existing ridge/RLS "
                 "identities. Not an integer exact-arithmetic, native HIA, end-to-end "
                 "agent, economic reward, or foundation-model validation.",
        "environment": {"python": platform.python_version(), "numpy": np.__version__,
                        "platform": platform.platform()},
        "seed_count_per_distribution": args.seeds,
        "distributed_controls": controls,
        "protected_subspace_controls": protection,
        "representation_control": representation,
        "scalar_merge_counterexample": scalar_merge_counterexample(),
        "missing_target_energy_control": energy,
        "checks": checks,
        "elapsed_seconds": time.perf_counter() - started,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": result["status"], "checks": checks,
                      "output": str(args.output),
                      "elapsed_seconds": result["elapsed_seconds"]}, indent=2))
    raise SystemExit(0 if all(checks.values()) else 1)


if __name__ == "__main__":
    main()
