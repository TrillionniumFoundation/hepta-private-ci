#!/usr/bin/env python3
"""Small fixed-feature streaming comparison, not a general BP replacement test."""

import argparse
import hashlib
import json
import os
import platform
import sys
import time
from pathlib import Path

# Bound the reference BLAS worker count before importing NumPy.
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np

Q = 1 << 24
P, K, BATCH, EPOCHS = 17, 4, 32, 16
RIDGE, PRODUCT_BUDGET = 1.0, 250_000


def data(seed):
    rng = np.random.default_rng(seed)
    base = rng.integers(-16, 17, size=(1024, 8), dtype=np.int64)
    # Correlated, fixed, dyadic input coordinates; no learned encoder.
    duplicate = np.clip(base + rng.integers(-1, 2, size=base.shape), -16, 16)
    raw = np.column_stack((base, duplicate, np.full(1024, 16, dtype=np.int64))) * (Q // 16)
    truth = rng.normal(size=(P, K))
    labels = (raw / Q @ truth).argmax(axis=1)
    target = np.eye(K, dtype=np.int64)[labels] * Q
    # Holdout is frozen before solver execution and never controls iteration,
    # spectrum, hyperparameters, or stopping. Training is deliberately non-IID
    # across time, but target/feature semantics remain unchanged.
    order = np.argsort(raw[:512, 0], kind="stable")
    return raw[:512][order], target[:512][order], raw[512:], target[512:]


def freeze(parameters):
    scaled = parameters * Q
    if not np.all(np.isfinite(scaled)):
        raise ValueError("non-finite parameter")
    rounded = np.sign(scaled) * np.floor(np.abs(scaled) + 0.5)
    # Reject in floating-point space before casting. A large finite value can
    # otherwise cast to INT64_MIN; np.abs(INT64_MIN) overflows and can silently
    # bypass the domain test. Every accepted rounded value fits int64 exactly.
    if np.any(np.abs(rounded) > 8 * Q):
        raise ValueError("Q24 parameter domain")
    return rounded.astype(np.int64)


def native_rule_loss(x_raw, y_raw, parameters_raw):
    # With |x|<=Q, |W|<=8Q and P=17, every accumulator fits signed i64.
    accumulators = x_raw @ parameters_raw
    outputs = np.where(accumulators >= 0, accumulators // Q, -((-accumulators) // Q))
    if np.any(np.abs(outputs) > 8 * Q):
        raise ValueError("Q24 output domain")
    errors = (outputs - y_raw) / Q
    return float(np.square(errors).sum()), float(np.mean(outputs.argmax(axis=1) == y_raw.argmax(axis=1)))


def cholesky_solve(h, b):
    """Explicit loops make the dominant multiply-count convention reviewable."""
    factor = np.zeros_like(h)
    for i in range(P):
        for j in range(i + 1):
            residual = h[i, j] - factor[i, :j] @ factor[j, :j]
            factor[i, j] = np.sqrt(residual) if i == j else residual / factor[j, j]
    solution = b.copy()
    for i in range(P):
        solution[i] = (solution[i] - factor[i, :i] @ solution[:i]) / factor[i, i]
    for i in range(P - 1, -1, -1):
        solution[i] = (solution[i] - factor[i + 1:, i] @ solution[i + 1:]) / factor[i, i]
    return solution


def objective(x, y, w):
    return float(np.square(x @ w - y).sum() + RIDGE * np.square(w).sum())


def execute(seed, method, adam_rate=0.03):
    x_raw, y_raw, holdout_x, holdout_y = data(seed)
    # This correctness oracle is outside every method's clock. Giving the
    # accelerated gradient method its exact Hessian spectral bounds for free
    # favors that baseline; it is explicitly not a production cost model.
    spectra, optima = [], []
    for n in range(BATCH, 513, BATCH):
        x, y = x_raw[:n] / Q, y_raw[:n] / Q
        h, b = x.T @ x + RIDGE * np.eye(P), x.T @ y
        spectra.append(np.linalg.eigvalsh(h)[[0, -1]])
        optima.append(np.linalg.solve(h, b))
    parameters = np.zeros((P, K))
    gram_raw, rhs_raw = np.zeros((P, P), dtype=np.int64), np.zeros((P, K), dtype=np.int64)
    first_moment, second_moment = np.zeros_like(parameters), np.zeros_like(parameters)
    adam_step = 0
    epochs = []
    method_started, cpu_started = time.perf_counter_ns(), time.process_time_ns()
    for epoch, n in enumerate(range(BATCH, 513, BATCH)):
        epoch_started = time.perf_counter_ns()
        # Raw validation and conversion are included for each method.
        new_x, new_y = x_raw[n - BATCH:n], y_raw[n - BATCH:n]
        assert np.all(np.abs(new_x) <= Q) and np.all((new_y == 0) | (new_y == Q))
        assert np.all(new_y.sum(axis=1) == Q)
        x, y = x_raw[:n] / Q, y_raw[:n] / Q
        if method in ("moments_cholesky", "moments_lapack"):
            gram_raw += new_x.T @ new_x
            rhs_raw += new_x.T @ new_y
            h, b = gram_raw / Q**2 + RIDGE * np.eye(P), rhs_raw / Q**2
            parameters = cholesky_solve(h, b) if method == "moments_cholesky" else np.linalg.solve(h, b)
            # Excludes additions/divisions, allocation, hashing, and square
            # roots. This is an explicitly limited dominant-product budget.
            factor_products = ((P**3 - P) // 6 + K * P * (P - 1)) if method == "moments_cholesky" else (2 * P**3 + 3 * P * P * K)
            products = BATCH * P * P + BATCH * P * K + factor_products
            steps = 1
        elif method == "moments_accelerated_gradient_free_spectrum":
            # Share exactly the same sufficient-statistic reuse as the direct
            # solvers, and charge every update of those statistics. This
            # separates moment reuse from the choice of gradient vs solve.
            gram_raw += new_x.T @ new_x
            rhs_raw += new_x.T @ new_y
            h, b = gram_raw / Q**2 + RIDGE * np.eye(P), rhs_raw / Q**2
            preprocessing_products = BATCH * P * P + BATCH * P * K
            per_step = P * P * K + 16 * P * K
            steps = (PRODUCT_BUDGET - preprocessing_products) // per_step
            assert steps > 0
            lower, upper = spectra[epoch]
            momentum = (np.sqrt(upper) - np.sqrt(lower)) / (np.sqrt(upper) + np.sqrt(lower))
            lookahead = parameters.copy()
            for _ in range(steps):
                gradient = h @ lookahead - b
                updated = lookahead - gradient / upper
                lookahead = updated + momentum * (updated - parameters)
                parameters = updated
            products = preprocessing_products + per_step * steps
        else:
            # Include a conservative allowance for parameter-wise Adam/momentum
            # multiplications. Powers, divisions, square roots and additions
            # remain outside this explicitly limited product proxy.
            per_step = 2 * n * P * K + 16 * P * K
            steps = PRODUCT_BUDGET // per_step
            assert steps > 0
            lower, upper = spectra[epoch]
            momentum = (np.sqrt(upper) - np.sqrt(lower)) / (np.sqrt(upper) + np.sqrt(lower))
            lookahead = parameters.copy()
            for _ in range(steps):
                base = lookahead if method == "accelerated_gradient_free_spectrum" else parameters
                gradient = x.T @ (x @ base - y) + RIDGE * base
                if method == "accelerated_gradient_free_spectrum":
                    updated = base - gradient / upper
                    lookahead = updated + momentum * (updated - parameters)
                    parameters = updated
                else:
                    adam_step += 1
                    first_moment = 0.9 * first_moment + 0.1 * gradient
                    second_moment = 0.999 * second_moment + 0.001 * gradient**2
                    parameters -= adam_rate * (first_moment / (1 - 0.9**adam_step)) / (np.sqrt(second_moment / (1 - 0.999**adam_step)) + 1e-8)
            products = per_step * steps
        assert products <= PRODUCT_BUDGET
        # Publication/assessment uses Q24. Iterative optimizers keep their FP64
        # master parameters (and Adam moments) across epochs; they do not
        # reconstruct training state from the published Q24 coefficients alone.
        frozen = freeze(parameters)
        current_loss, _ = native_rule_loss(x_raw[:n], y_raw[:n], frozen)
        holdout_loss, accuracy = native_rule_loss(holdout_x, holdout_y, frozen)
        real_frozen = frozen / Q
        excess = objective(x, y, real_frozen) - objective(x, y, optima[epoch])
        assert excess >= -1e-9
        epochs.append({"epoch": epoch + 1, "training_rows": n, "solver_steps": steps,
                       "dominant_products": products, "elapsed_ns": time.perf_counter_ns() - epoch_started,
                       "parameters_sha256_big_endian_i64": hashlib.sha256(frozen.astype(">i8").tobytes()).hexdigest(),
                       "cumulative_affine_objective_gap": max(0.0, excess),
                       "q24_rule_train_sse": current_loss, "holdout_mse": holdout_loss / (512 * K),
                       "holdout_accuracy": accuracy})
    return {"seed": seed, "method": method, "adam_rate": adam_rate if method == "adam" else None,
            "elapsed_ns": time.perf_counter_ns() - method_started,
            "process_cpu_ns": time.process_time_ns() - cpu_started,
            "final": epochs[-1], "epochs": epochs}


def run():
    started, cpu_started = time.perf_counter_ns(), time.process_time_ns()
    # Select only on a disjoint calibration stream's final TRAIN objective.
    calibration = [execute(480000, "adam", rate) for rate in (0.01, 0.03, 0.1)]
    selected_rate = min(calibration, key=lambda r: r["final"]["cumulative_affine_objective_gap"])["adam_rate"]
    results = [execute(seed, method, selected_rate) for seed in (481001, 481002, 481003, 481004)
               for method in ("moments_cholesky", "moments_lapack", "moments_accelerated_gradient_free_spectrum",
                              "accelerated_gradient_free_spectrum", "adam")]
    for seed in (481001, 481002, 481003, 481004):
        explicit = next(row for row in results if row["seed"] == seed and row["method"] == "moments_cholesky")
        compiled = next(row for row in results if row["seed"] == seed and row["method"] == "moments_lapack")
        assert all(a["parameters_sha256_big_endian_i64"] == b["parameters_sha256_big_endian_i64"]
                   and a["q24_rule_train_sse"] == b["q24_rule_train_sse"] and a["holdout_mse"] == b["holdout_mse"]
                   for a, b in zip(explicit["epochs"], compiled["epochs"]))
    return {"status": "all bounded streaming comparisons completed", "results": results,
            "calibration": [{"rate": r["adam_rate"], "final_train_gap": r["final"]["cumulative_affine_objective_gap"]} for r in calibration],
            "selected_adam_rate": selected_rate, "elapsed_ns_including_calibration_and_oracles": time.perf_counter_ns() - started,
            "process_cpu_ns_including_calibration_and_oracles": time.process_time_ns() - cpu_started,
            "dimensions": {"features_including_bias": P, "outputs": K, "epochs": EPOCHS, "batch": BATCH, "holdout": 512},
            "per_epoch_dominant_product_budget": PRODUCT_BUDGET,
            "budget_scope": "Dominant multiplications only. LAPACK uses a conservative conventional dense-solve work estimate, not measured vendor instructions. Not equal wall time, complete operations, native runtime cost, or a general BP budget. Accelerated gradient receives exact Hessian spectral bounds for free.",
            "comparison_revision": "Adds moments plus accelerated gradient to distinguish sufficient-statistic reuse from solver choice; all methods retain the same per-epoch product cap.",
            "optimizer_state_scope": "Iterative methods carry FP64 master parameters across epochs; Adam also retains its first/second moments and step index. Q24 publication is for evaluation, not an optimizer-state reset or a cold recovery experiment.",
            "timing_scope": "Per-method clocks include raw validation/conversion, all updates, Q24 freeze, full cumulative and holdout evaluation. Common synthetic generation, correctness oracle and calibration separately reported. No permission, encoder, network, checkpoint fsync or service cost exists in this reference.",
            "objective": "SUM squared error + lambda=1 times distance to initial zero prior; fixed dyadic features and one-hot outputs across all epochs",
            "python": sys.version, "numpy": np.__version__, "platform": platform.platform(),
            "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "native_rust_executed": False, "gpu_used": False, "external_models_called": False,
            "scope": "Synthetic frozen-feature readout only. No learned encoder, actual agent traces, cross-user usefulness, foundation model or production speedup claim."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    receipt = run()
    args.output.write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({k: v for k, v in receipt.items() if k != "results"}, indent=2))
    for row in receipt["results"]:
        print(json.dumps({k: v for k, v in row.items() if k != "epochs"}))
