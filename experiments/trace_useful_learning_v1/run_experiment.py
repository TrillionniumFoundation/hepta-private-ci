#!/usr/bin/env python3
"""Synthetic fixed-feature Cell learning, with exact moments and native comparison.

All targets are generated observations. The affine objective is
SSE + lambda * ||W - prior||^2, including bias. Explicit NumPy gradients equal
BP's derivatives for this layer; no backbone, tokenizer, GPU or WAN is measured.
"""

import argparse
import csv
import hashlib
import json
import math
import platform
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import scipy
from scipy.optimize import minimize
from scipy.stats import t as student_t
from threadpoolctl import threadpool_info, threadpool_limits

Q24 = 1 << 24
SEEDS = [101, 103, 107, 109, 113, 127, 131, 137, 139, 149,
         151, 157, 163, 167, 173, 179, 181, 191, 193, 197]
PROTOCOL = {
    "schema": "hepta.synthetic-trace-learning.v1",
    "population": "independent synthetic problems; users are generated groups",
    "target_semantics": "three explicitly observed numeric action outputs in a simulator; not hidden teacher logits",
    "development_seeds": [11, 13],
    "fit_roles": "non-IID train users; disjoint validation/test streams; independent changed-task stress test",
    "seeds": SEEDS, "features": 12, "actions": 3,
    "client_rows": [12, 24, 36, 48, 60, 72, 84, 96],
    "validation_users": 4, "test_users": 12, "heldout_rows_per_user": 64,
    "regularization": 1.0,
    "prior": "nonzero frozen Q24 affine prior; bias regularized",
    "adam_learning_rates": [0.003, 0.01, 0.03, 0.1],
    "adam_epoch_checkpoints": [8, 32, 128, 512], "adam_minibatch": 32,
    "optimizer_selection": "lowest validation MSE, then objective, then grid order",
    "lbfgs": {"maxiter": 2000, "ftol": 2.220446049250313e-16, "gtol": 1e-10},
    "timing": "one BLAS thread; CPU/wall; optimizer search cost retained",
    "routing_rtt_ms_scenarios": [0.0, 1.0, 10.0, 50.0],
    "latency_penalty_per_ms": 0.002,
    "head_compute_ms_assumption": 0.2, "router_compute_ms_assumption": 0.1,
    "authority": "research_only_no_selection_no_reward_no_model_release",
}


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def timed(function, *args):
    wall, cpu = time.perf_counter(), time.process_time()
    value = function(*args)
    return value, time.perf_counter() - wall, time.process_time() - cpu


def quantize(values):
    return np.rint(np.asarray(values) * Q24).astype(np.int64)


@dataclass(frozen=True)
class Contract:
    encoder: str
    feature_schema: str
    normalization: str
    target_units: str
    objective: str
    prior: str
    generation: int
    width: int
    action_ids: tuple


@dataclass
class Moments:
    contract: Contract
    sample_ids: frozenset
    gram: np.ndarray
    rhs: np.ndarray

    @classmethod
    def from_rows(cls, contract, identifiers, features_q24, targets_q24):
        if not 0 < len(identifiers) <= 65536 or len(set(identifiers)) != len(identifiers):
            raise ValueError("empty, duplicate or over-capacity samples")
        if features_q24.shape != (len(identifiers), contract.width):
            raise ValueError("feature shape")
        if targets_q24.shape != (len(identifiers), len(contract.action_ids)):
            raise ValueError("target shape")
        if not 1 <= contract.width <= 64 or not 1 <= len(contract.action_ids) <= 16:
            raise ValueError("contract dimensions")
        if max(np.abs(features_q24).max(), np.abs(targets_q24).max()) > 8 * Q24:
            raise ValueError("Q24 range")
        # Python integers independently reproduce bounded Rust i128 moments.
        x = np.column_stack((features_q24, np.full(len(identifiers), Q24))).astype(object)
        y = targets_q24.astype(object)
        return cls(contract, frozenset(identifiers), x.T @ x, x.T @ y)

    def merge(self, other):
        if self.contract != other.contract:
            raise ValueError("semantic contract mismatch")
        if self.sample_ids & other.sample_ids:
            raise ValueError("duplicate sample")
        if len(self.sample_ids) + len(other.sample_ids) > 65536:
            raise ValueError("sample capacity")
        return Moments(self.contract, self.sample_ids | other.sample_ids,
                       self.gram + other.gram, self.rhs + other.rhs)

    def solve(self, regularization, prior):
        gram = np.asarray(self.gram, dtype=np.float64) / Q24**2
        rhs = np.asarray(self.rhs, dtype=np.float64) / Q24**2
        return np.linalg.solve(gram + regularization * np.eye(len(prior)),
                               rhs + regularization * prior)


def objective(x, y, weights, prior, regularization=1.0):
    return float(np.sum((x @ weights - y)**2)
                 + regularization * np.sum((weights - prior)**2))


def gradient_fit(x, y, prior):
    """Strong full-batch gradient baseline with the identical affine objective."""
    shape = prior.shape

    def loss_gradient(flat):
        weights = flat.reshape(shape)
        error = x @ weights - y
        loss = (np.sum(error**2) + np.sum((weights - prior)**2)) / (2 * len(x))
        gradient = (x.T @ error + weights - prior) / len(x)
        return float(loss), gradient.ravel()

    result = minimize(loss_gradient, prior.ravel(), method="L-BFGS-B", jac=True,
                      options=PROTOCOL["lbfgs"])
    return result.x.reshape(shape), {
        "success": bool(result.success), "iterations": int(result.nit),
        "function_evaluations": int(result.nfev), "message": str(result.message),
        "gradient_max": float(np.max(np.abs(result.jac))),
    }


def adam_search(x, y, validation_x, validation_y, prior, seed):
    """Tune epoch/minibatch schedules on validation only; keep all search costs."""
    checkpoints, candidates = set(PROTOCOL["adam_epoch_checkpoints"]), []
    for rate in PROTOCOL["adam_learning_rates"]:
        rng = np.random.default_rng(seed + 17011)
        weights, first, second = prior.copy(), np.zeros_like(prior), np.zeros_like(prior)
        update, start_wall, start_cpu = 0, time.perf_counter(), time.process_time()
        for epoch in range(1, max(checkpoints) + 1):
            order = rng.permutation(len(x))
            for start in range(0, len(x), PROTOCOL["adam_minibatch"]):
                batch = order[start:start + PROTOCOL["adam_minibatch"]]
                gradient = x[batch].T @ (x[batch] @ weights - y[batch]) / len(batch)
                gradient += (weights - prior) / len(x)
                update += 1
                first = 0.9 * first + 0.1 * gradient
                second = 0.999 * second + 0.001 * gradient**2
                weights -= rate * (first / (1 - 0.9**update)) / (
                    np.sqrt(second / (1 - 0.999**update)) + 1e-8)
            if epoch in checkpoints:
                candidates.append({
                    "rate": rate, "epochs": epoch, "updates": update,
                    "validation_mse": float(np.mean((validation_x @ weights - validation_y)**2)),
                    "objective": objective(x, y, weights, prior), "weights": weights.copy(),
                    "prefix_wall_seconds": time.perf_counter() - start_wall,
                    "prefix_cpu_seconds": time.process_time() - start_cpu,
                })
    selected = min(candidates, key=lambda c: (c["validation_mse"], c["objective"]))
    public = [{k: v for k, v in row.items() if k != "weights"} for row in candidates]
    return selected["weights"], {k: v for k, v in selected.items() if k != "weights"}, public


def recursive_fit(x, y, prior):
    inverse, weights = np.eye(x.shape[1]), prior.copy()
    for row, target in zip(x, y):
        projected = inverse @ row
        gain = projected / (1.0 + row @ projected)
        weights += np.outer(gain, target - row @ weights)
        inverse -= np.outer(gain, projected)
        inverse = (inverse + inverse.T) * 0.5
    return weights


def data_groups(seed, counts, truth, stream):
    rng = np.random.default_rng(seed + stream)
    feature_rows, target_rows, identifiers, groups = [], [], [], []
    for user, count in enumerate(counts):
        mean = rng.uniform(-0.55, 0.55, truth.shape[0] - 1)
        scale = rng.uniform(0.10, 0.45, truth.shape[0] - 1)
        features = np.clip(rng.normal(size=(count, len(mean))) * scale + mean, -1.0, 1.0)
        target = np.column_stack((features, np.ones(count))) @ truth
        target += rng.normal(0.0, 0.08, target.shape)
        feature_rows.append(quantize(features)); target_rows.append(quantize(target))
        identifiers.extend(digest([seed, stream, user, row]) for row in range(count))
        groups.extend([user] * count)
    return np.vstack(feature_rows), np.vstack(target_rows), identifiers, np.asarray(groups)


def float_xy(features, targets):
    return np.column_stack((features / Q24, np.ones(len(features)))), targets / Q24


def bounded_q24_forward(features_q24, weights_q24, bias_q24):
    """Integer reference for every head row, including value and uncertainty."""
    accum = (features_q24.astype(object) @ weights_q24.T.astype(object)
             + bias_q24.astype(object) * Q24)
    # Python // floors negatives; Rust checked_div truncates toward zero.
    scores_q24 = np.where(accum >= 0, accum // Q24, -((-accum) // Q24))
    assert np.max(np.abs(scores_q24)) <= 8 * Q24, "native head forward output range"
    return scores_q24


def fit_moments(contract, ids, features, targets, counts):
    result, locals_, start = None, [], 0
    for count in counts:
        end = start + count
        local = Moments.from_rows(contract, ids[start:end], features[start:end], targets[start:end])
        result = local if result is None else result.merge(local)
        locals_.append(local); start = end
    if start != len(ids):
        raise ValueError("partition coverage")
    return result, locals_


def native_comparison(binary, contract, prior, ids, features, targets, counts,
                      test_features, test_targets, expected, seed, output):
    """Read actual native fitted CellHead bytes, then use an exact Q24 reference.

    The heldout forward below is a Python replica of CellHead's integer affine
    calculation (truncation toward zero), not a native inference benchmark.
    Cold process timings are kept separate from in-process Python solver costs.
    """
    actions, width = targets.shape[1], features.shape[1]
    prior_rows = np.vstack((quantize(prior[:-1].T),
                           np.full((1, width), Q24 // 100),
                           np.zeros((1, width), dtype=np.int64)))
    prior_bias = np.concatenate((quantize(prior[-1]), [Q24 // 8, Q24 // 8]))
    rows = [{"sample_id": identifier, "features_q24": feature.tolist(),
             "targets_q24": target.tolist()}
            for identifier, feature, target in zip(ids, features, targets)]
    request = {
        "cell_id": "synthetic.trace.cell", "generation": contract.generation,
        "encoder_digest": contract.encoder,
        "feature_schema_digest": contract.feature_schema,
        "normalization_digest": contract.normalization,
        "target_units_digest": contract.target_units,
        "action_ids": list(contract.action_ids), "feature_width": width,
        "prior_weights_q24": prior_rows.ravel().tolist(),
        "prior_bias_q24": prior_bias.tolist(), "abstain_threshold_q24": Q24 // 2,
        "regularization_q24": Q24,
    }

    def call(shards):
        encoded = json.dumps({**request, "shards": shards}, separators=(",", ":"))
        result = subprocess.run([str(binary)], input=encoded, text=True,
                                capture_output=True, timeout=60, check=False)
        if result.returncode != 0:
            raise RuntimeError(f"native solver failed: {result.stderr}")
        return json.loads(result.stdout)

    central, central_wall, _ = timed(call, [rows])
    shards, start = [], 0
    for count in counts:
        shards.append(rows[start:start + count]); start += count
    merged, merged_wall, _ = timed(call, shards)
    assert central == merged, "native pooled/merged bytes differ"
    native_rows = np.asarray(merged["weights_q24"], dtype=np.int64).reshape(actions + 2, width)
    native_bias = np.asarray(merged["bias_q24"], dtype=np.int64)
    assert np.array_equal(native_rows[actions:], prior_rows[actions:])
    assert np.array_equal(native_bias[actions:], prior_bias[actions:])
    coefficients = np.vstack((native_rows[:actions].T, native_bias[:actions])) / Q24
    coefficient_error = float(np.max(np.abs(coefficients - expected)))
    assert coefficient_error <= 0.5001 / Q24, "native coefficients exceed one rounding step"
    all_scores_q24 = bounded_q24_forward(test_features, native_rows, native_bias)
    scores_q24 = all_scores_q24[:, :actions]
    prediction = np.asarray(scores_q24, dtype=float) / Q24
    _, test_y = float_xy(test_features, test_targets)
    floating_prediction = np.column_stack((test_features / Q24, np.ones(len(test_features)))) @ expected
    observed_error_q24 = float(np.max(np.abs(prediction - floating_prediction)) * Q24)
    assert observed_error_q24 <= merged["quantization_output_bound_q24"] + 1e-5
    assert merged["sample_count"] == len(ids)
    assert merged["training_or_publication_permission"] is False
    duplicate = {**request, "shards": shards + [[rows[0]]]}
    denied = subprocess.run([str(binary)], input=json.dumps(duplicate), text=True,
                            capture_output=True, timeout=60, check=False)
    assert denied.returncode != 0, "native duplicate replay must fail"
    if not (output / "native_input.json").exists():
        (output / "native_input.json").write_text(json.dumps({**request, "shards": shards}, indent=2) + "\n")
    (output / f"native_{seed}.json").write_text(json.dumps({
        "central": central, "merged": merged,
        "duplicate_rejection": {"returncode": denied.returncode, "stderr": denied.stderr.strip()},
    }, indent=2) + "\n")
    return {
        "seed": seed, "native_quantized_test_mse": float(np.mean((prediction - test_y)**2)),
        "native_coefficient_max_error": coefficient_error,
        "native_output_max_error_q24": observed_error_q24,
        "native_normal_residual": merged["quantized_normal_residual"],
        "native_rounding_bound_q24": merged["quantization_output_bound_q24"],
        "native_central_cold_wall_seconds": central_wall,
        "native_merged_cold_wall_seconds": merged_wall,
        "native_exact_shard_equivalence": True, "native_duplicate_rejected": True,
        "native_nonaction_rows_preserved": True,
        "native_head_digest": merged["head_digest"],
    }


def solver_panel(seed, native_binary, output):
    rng = np.random.default_rng(seed)
    width, actions = PROTOCOL["features"], PROTOCOL["actions"]
    truth = rng.normal(0.0, 0.28, (width + 1, actions))
    prior = quantize(rng.normal(0.0, 0.04, truth.shape)) / Q24
    counts = PROTOCOL["client_rows"]
    features, targets, ids, _ = data_groups(seed, counts, truth, 1000)
    valid_features, valid_targets, valid_ids, _ = data_groups(seed, [64] * 4, truth, 2000)
    test_features, test_targets, test_ids, test_users = data_groups(seed, [64] * 12, truth, 3000)
    assert not set(ids) & set(valid_ids) and not set(ids) & set(test_ids)
    assert not set(valid_ids) & set(test_ids)
    x, y = float_xy(features, targets)
    vx, vy = float_xy(valid_features, valid_targets)
    tx, ty = float_xy(test_features, test_targets)
    unseen_truth = truth + rng.normal(0.0, 0.5, truth.shape)
    unseen_f, unseen_y, _, _ = data_groups(seed, [64] * 12, unseen_truth, 3500)
    ux, uy = float_xy(unseen_f, unseen_y)
    contract = Contract(digest(["frozen-synthetic-encoder", seed]), digest(["features", width]),
                        digest("clip[-1,1];Q24"), digest("observable-action-score"),
                        digest("SSE+lambda*prior-distance;bias-regularized;lambda=1"),
                        digest(prior.tolist()), 1, width,
                        tuple(f"action-{i}" for i in range(actions)))
    pooled, moment_wall, moment_cpu = timed(Moments.from_rows, contract, ids, features, targets)
    direct, solve_wall, solve_cpu = timed(pooled.solve, 1.0, prior)
    (merged, local_moments), merge_wall, merge_cpu = timed(
        fit_moments, contract, ids, features, targets, counts)
    assert np.array_equal(pooled.gram, merged.gram) and np.array_equal(pooled.rhs, merged.rhs)
    merged_weights, merged_solve_wall, merged_solve_cpu = timed(merged.solve, 1.0, prior)
    assert np.array_equal(direct, merged_weights)
    rls, rls_wall, rls_cpu = timed(recursive_fit, x, y, prior)
    assert np.max(np.abs(rls - direct)) < 1e-10
    (lbfgs, lbfgs_status), lbfgs_wall, lbfgs_cpu = timed(gradient_fit, x, y, prior)
    (adam, selected, candidates), adam_wall, adam_cpu = timed(adam_search, x, y, vx, vy, prior, seed)
    local_weights = [moment.solve(count / len(ids), prior) for moment, count in zip(local_moments, counts)]
    average = np.mean(local_weights, axis=0)
    weighted_average = np.average(local_weights, axis=0, weights=counts)
    reject_duplicate = reject_mismatch = False
    try:
        merged.merge(local_moments[0])
    except ValueError:
        reject_duplicate = True
    wrong_contract = Contract(**{**contract.__dict__, "encoder": digest("other-encoder")})
    wrong = Moments.from_rows(wrong_contract, [digest(["wrong", seed])], features[:1], targets[:1])
    try:
        merged.merge(wrong)
    except ValueError:
        reject_mismatch = True
    assert reject_duplicate and reject_mismatch
    methods = {
        "pooled_ridge": (direct, moment_wall + solve_wall, moment_cpu + solve_cpu),
        "merged_ridge": (merged_weights, merge_wall + merged_solve_wall, merge_cpu + merged_solve_cpu),
        "rls_online": (rls, rls_wall, rls_cpu), "lbfgs_affine_bp": (lbfgs, lbfgs_wall, lbfgs_cpu),
        "adam_minibatch_bp": (adam, selected["prefix_wall_seconds"], selected["prefix_cpu_seconds"]),
        "naive_head_mean": (average, None, None),
        "sample_weighted_head_mean": (weighted_average, None, None),
        "frozen_prior": (prior, 0.0, 0.0),
    }
    rows, user_rows = [], []
    optimum = objective(x, y, direct, prior)
    for name, (weights, wall, cpu) in methods.items():
        prediction = tx @ weights
        rows.append({"seed": seed, "method": name,
                     "test_mse": float(np.mean((prediction - ty)**2)),
                     "validation_mse": float(np.mean((vx @ weights - vy)**2)),
                     "new_task_test_mse": float(np.mean((ux @ weights - uy)**2)),
                     "objective": objective(x, y, weights, prior),
                     "objective_gap": objective(x, y, weights, prior) - optimum,
                     "coefficient_max_error": float(np.max(np.abs(weights - direct))),
                     "wall_seconds": wall, "cpu_seconds": cpu})
        for user in np.unique(test_users):
            mask = test_users == user
            user_rows.append({"seed": seed, "method": name, "test_user": int(user),
                              "rows": int(mask.sum()), "mse": float(np.mean((prediction[mask] - ty[mask])**2))})
    scaling = []
    for clients in (1, 2, 4, 8):
        n = sum(counts[:clients])
        reduced = Moments.from_rows(contract, ids[:n], features[:n], targets[:n])
        model = reduced.solve(1.0, prior)
        scaling.append({"seed": seed, "panel": "more_distinct_users_and_rows", "clients": clients,
                        "distinct_rows": n, "test_mse": float(np.mean((tx @ model - ty)**2)),
                        "coefficient_error_to_all_data": float(np.max(np.abs(model - direct))),
                        "estimated_upload_bytes": clients * ((width + 1)**2 + (width + 1) * actions) * 16 + n * 32})
    for clients in (1, 2, 4, 8, 16):
        partition = [len(part) for part in np.array_split(np.arange(len(ids)), clients)]
        combined, _ = fit_moments(contract, ids, features, targets, partition)
        model = combined.solve(1.0, prior)
        assert np.array_equal(model, direct)
        scaling.append({"seed": seed, "panel": "fixed_distinct_data_more_cells", "clients": clients,
                        "distinct_rows": len(ids), "test_mse": float(np.mean((tx @ model - ty)**2)),
                        "coefficient_error_to_all_data": float(np.max(np.abs(model - direct))),
                        "estimated_upload_bytes": clients * ((width + 1)**2 + (width + 1) * actions) * 16 + len(ids) * 32})
    native = native_comparison(native_binary, contract, prior, ids, features, targets, counts,
                               test_features, test_targets, direct, seed, output) if native_binary else None
    details = {"seed": seed, "dataset_digest": digest([features.tolist(), targets.tolist(), ids]),
               "train_rows": len(ids), "test_users": 12, "test_rows": len(test_ids),
               "contract": contract.__dict__, "exact_statistics_equal": True,
               "duplicate_rejected": reject_duplicate, "encoder_mismatch_rejected": reject_mismatch,
               "lbfgs": lbfgs_status, "adam_selected": selected, "adam_candidates": candidates,
               "adam_total_search_wall_seconds": adam_wall, "adam_total_search_cpu_seconds": adam_cpu,
               "direct_moments_wall_seconds": moment_wall, "direct_solve_wall_seconds": solve_wall,
               "native": native}
    return rows, user_rows, scaling, details


def routing_groups(seed, stream, user_count, truths):
    rng = np.random.default_rng(seed + stream)
    base, tasks, users, cues, target_rows = [], [], [], [], []
    for user in range(user_count):
        probability = rng.uniform(0.15, 0.85)
        task = (rng.random(64) < probability).astype(int)
        center = rng.uniform(-0.3, 0.3, truths.shape[1] - 1)
        features = np.clip(rng.normal(size=(64, len(center))) * 0.45 + center, -1, 1)
        design = np.column_stack((features, np.ones(64)))
        target = np.einsum("bf,bfo->bo", design, truths[task])
        target += rng.normal(0, 0.04, target.shape)
        base.append(design); tasks.extend(task); users.extend([user] * 64)
        cues.extend(2 * task - 1 + rng.normal(0, 0.65, 64)); target_rows.append(target)
    return np.vstack(base), np.vstack(target_rows), np.asarray(tasks), np.asarray(users), np.asarray(cues)


def ridge_float(x, y):
    return np.linalg.solve(x.T @ x + np.eye(x.shape[1]), x.T @ y)


def routing_panel(seed):
    rng = np.random.default_rng(seed + 20000)
    truths = rng.normal(0, 0.7, (2, 7, 3))
    train_x, train_y, train_task, _, _ = routing_groups(seed, 21000, 8, truths)
    fit_x, fit_y, _, _, fit_cue = routing_groups(seed, 22000, 4, truths)
    select_x, select_y, _, _, _ = routing_groups(seed, 23000, 4, truths)
    test_x, test_y, test_task, test_users, test_cue = routing_groups(seed, 24000, 12, truths)
    experts = np.stack([ridge_float(train_x[train_task == task], train_y[train_task == task])
                        for task in (0, 1)])
    pooled = ridge_float(train_x, train_y)
    fit_scores = np.einsum("bf,kfo->bko", fit_x, experts)
    fit_labels = np.argmax(fit_y, axis=1)
    fit_utility = (np.argmax(fit_scores, axis=2) == fit_labels[:, None]).astype(float)
    router_x = np.column_stack((fit_cue, fit_x))
    router, router_wall, router_cpu = timed(ridge_float, router_x, fit_utility)
    select_scores = np.einsum("bf,kfo->bko", select_x, experts)
    select_labels = np.argmax(select_y, axis=1)
    single_accuracies = np.mean(np.argmax(select_scores, axis=2) == select_labels[:, None], axis=0)
    best_single = int(np.argmax(single_accuracies))
    all_scores = np.einsum("bf,kfo->bko", test_x, experts)
    routed_choice = np.argmax(np.column_stack((test_cue, test_x)) @ router, axis=1)
    fixed_choice = (test_cue > 0).astype(int)
    random_choice = rng.integers(0, 2, len(test_x))
    target = np.argmax(test_y, axis=1)
    index = np.arange(len(test_x))
    selected_scores = all_scores[index, routed_choice]
    majority = int(np.argmax(np.bincount(np.argmax(train_y, axis=1), minlength=3)))
    policies = {
        "best_single_validation_selected": (np.argmax(all_scores[:, best_single], axis=1), 1, False),
        "pooled_single_head": (np.argmax(test_x @ pooled, axis=1), 1, False),
        "two_head_logit_mean": (np.argmax(np.mean(all_scores, axis=1), axis=1), 2, False),
        "fixed_cue_scheduler": (np.argmax(all_scores[index, fixed_choice], axis=1), 1, False),
        "random_sparse_router": (np.argmax(all_scores[index, random_choice], axis=1), 1, False),
        "learned_sparse_router": (np.argmax(selected_scores, axis=1), 1, True),
        "learned_shuffled_messages": (np.argmax(selected_scores[rng.permutation(len(test_x))], axis=1), 1, True),
        "learned_without_messages": (np.full(len(test_x), majority), 0, True),
    }
    # More exact copies do not add information; keep their costs in the record.
    for copies in (4, 8, 16):
        policies[f"duplicate_experts_{copies}"] = (
            np.argmax(np.mean(all_scores, axis=1), axis=1), copies, False)
    rows, user_rows = [], []
    for name, (prediction, calls, learned) in policies.items():
        correct = prediction == target
        accuracy = float(np.mean(correct))
        for user in np.unique(test_users):
            mask = test_users == user
            user_rows.append({"seed": seed, "method": name, "test_user": int(user),
                              "rows": int(mask.sum()), "accuracy": float(np.mean(correct[mask]))})
        for rtt in PROTOCOL["routing_rtt_ms_scenarios"]:
            # Parallel experts: one RTT, not calls*RTT. Network queueing omitted.
            latency = (rtt + PROTOCOL["head_compute_ms_assumption"]) if calls else 0.0
            if learned:
                latency += PROTOCOL["router_compute_ms_assumption"]
            # A local pooled head avoids a remote hop; scenario explicitly local.
            if name == "pooled_single_head":
                latency = PROTOCOL["head_compute_ms_assumption"]
            rows.append({"seed": seed, "method": name, "accuracy": accuracy,
                         "rtt_ms_assumption": rtt, "latency_ms_assumption": latency,
                         "useful_utility_scenario": accuracy - PROTOCOL["latency_penalty_per_ms"] * latency,
                         "head_calls": calls,
                         "numeric_payload_bytes_estimate": 0 if name == "pooled_single_head" else calls * (6 + 3) * 8,
                         "graph_discovered": False})
    details = {"seed": seed, "train_users": 8, "router_fit_users": 4,
               "selection_users": 4, "final_test_users": 12, "test_rows": len(target),
               "best_single_selected": best_single,
               "selection_single_accuracies": single_accuracies.tolist(),
               "router_fit_wall_seconds": router_wall, "router_fit_cpu_seconds": router_cpu,
               "routing_true_task_accuracy": float(np.mean(routed_choice == test_task)),
               "fixed_cue_true_task_accuracy": float(np.mean(fixed_choice == test_task)),
               "graph": "fixed two experts, not automatic graph discovery",
               "role_split": "independent generated users/streams; final labels never choose model"}
    return rows, user_rows, details


def misspecification_panel(seed):
    rng = np.random.default_rng(seed + 30000)
    base = rng.uniform(-1, 1, (512, 3))
    x = np.vstack((base, base))
    task = np.concatenate((np.ones(512), -np.ones(512)))
    y = (x[:, 0] * task)[:, None]
    design = np.column_stack((x, np.ones(len(x))))
    fixed = ridge_float(design, y)
    enriched_x = np.column_stack((x, task * x[:, 0], np.ones(len(x))))
    enriched = ridge_float(enriched_x, y)
    lower_bound = float(np.mean(base[:, 0]**2))
    error = float(np.mean((design @ fixed - y)**2))
    assert abs(error - lower_bound) < 1e-12
    return {"seed": seed, "paired_rows": len(x), "fixed_basis_mse": error,
            "information_lower_bound_mse": lower_bound,
            "task_interaction_feature_mse": float(np.mean((enriched_x @ enriched - y)**2)),
            "coefficient_max": float(np.max(np.abs(fixed))),
            "heldout_quality_claim": False}


def write_csv(path, rows):
    if not rows:
        return
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)


def interval(values):
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    if not len(values):
        return "unmeasured"
    mean = float(np.mean(values))
    if len(values) == 1:
        return f"{mean:.6g} (n=1)"
    radius = float(student_t.ppf(0.975, len(values) - 1) * np.std(values, ddof=1) / np.sqrt(len(values)))
    return f"{mean:.6g} [{mean - radius:.6g}, {mean + radius:.6g}]"


def create_report(output, seeds, solvers, scaling, routing, misspec, details, native):
    lines = [
        "# Synthetic fixed-feature learning: recorded results", "",
        f"Independent synthetic problem seeds: **{len(seeds)}**. Fixed protocol is in `protocol.json`; raw per-seed and per-user metrics are retained.", "",
        "These are observable synthetic numeric action-score traces, not LLM-generated text, real users, an autonomous neural graph, a WAN trial, or proof of useful work. Training and final-test user identities/streams are disjoint. A different task uses a newly drawn target function; it is deliberately outside the trained task.", "",
        "Intervals below are mean and two-sided 95% Student-t intervals across independent seeds. They describe this generator only. User rows within a seed are not counted as independent experimental replications. There is no multiple-comparison qualification claim.", "",
        "## Same affine ridge objective", "",
        "Every optimizer uses the same data, frozen features, nonzero prior and SSE + ||W-prior||² objective, including regularized bias. Adam is selected by validation from all 16 rate/epoch candidates; all candidates and the entire search cost are recorded. L-BFGS is an additional strong gradient baseline. For an affine head these explicit gradients are the same derivatives as BP, but no autograd framework/backbone is benchmarked.", "",
        "| Method | Test MSE | New-task test MSE | Objective gap | Wall seconds |",
        "|---|---:|---:|---:|---:|",
    ]
    for method in dict.fromkeys(row["method"] for row in solvers):
        chosen = [row for row in solvers if row["method"] == method]
        lines.append("| " + method + " | " + " | ".join(interval([r[key] for r in chosen]) for key in
                     ("test_mse", "new_task_test_mse", "objective_gap", "wall_seconds")) + " |")
    lines += ["", "Python ridge timing includes exact arbitrary-precision integer moment formation and float solve. Merged timing includes serial shard construction and merging; it is not a claim of parallel network speedup. RLS is sequential online updating. Adam's table time is its selected training prefix; its total tuning cost is shown separately. Head-mean timings are deliberately unmeasured.", "",
              f"Adam entire search wall seconds: {interval([d['solver']['adam_total_search_wall_seconds'] for d in details])}.", "",
              "Stats aggregation is exactly equal to pooled moments in every recorded seed; RLS agrees numerically. Local heads used lambda_i=n_i/N, so the averaging comparison does not accidentally add the prior once per client. They still differ from the pooled optimum on non-IID data. This is a fixed-feature convex result, not a global BP replacement theorem.", "",
              "## Actual native Q24 solver", ""]
    if native:
        lines += [
            "The Rust `head_ridge_fit` binary consumes all training rows, constructs real `HeadStatisticsV1`, merges them, and emits the actual fitted `CellHeadV1` bytes. It ran once as a single shard and once as eight shards per seed. Outputs match exactly, duplicates fail, and untouched value/uncertainty rows remain byte-identical. Heldout MSE below is computed with a Python integer reference from those native output bytes; this is not a native forward latency measurement.", "",
            "| Metric | Across-seed mean [95% interval] |", "|---|---:|"]
        for key in ("native_quantized_test_mse", "native_coefficient_max_error", "native_output_max_error_q24",
                    "native_normal_residual", "native_central_cold_wall_seconds", "native_merged_cold_wall_seconds"):
            lines.append(f"| {key} | {interval([r[key] for r in native])} |")
        lines += ["", "Cold native process time includes process launch and JSON ingestion; compare it only as end-to-end cold caller cost, not against an in-process optimizer kernel. Compiler/build time is excluded. Raw inputs for the first seed and every native response are retained.", ""]
    else:
        lines += ["Native binary was not supplied for this run. No native equivalence claim is made.", ""]
    lines += ["## More users versus more copies of the same information", "",
              "| Panel | Cells/users | Distinct rows | Test MSE | Estimated uploaded bytes |",
              "|---|---:|---:|---:|---:|"]
    groups = dict.fromkeys((r["panel"], r["clients"]) for r in scaling)
    for panel, clients in groups:
        chosen = [r for r in scaling if (r["panel"], r["clients"]) == (panel, clients)]
        lines.append(f"| {panel} | {clients} | {chosen[0]['distinct_rows']} | {interval([r['test_mse'] for r in chosen])} | {chosen[0]['estimated_upload_bytes']} |")
    lines += ["", "Bytes are a simple numeric wire estimate: full i128 Gram/RHS matrices plus 32-byte sample IDs. They exclude envelopes, signatures, transport, source evidence and retransmission. Increasing cells at fixed distinct data leaves the model exactly unchanged and increases uploaded matrices. Additional distinct-user data can help in this matched generator; it does not imply monotonic benefit from arbitrary users, duplicates, poisoned or incompatible data.", "",
              "## Sparse routing and communication tradeoff", "",
              "This routing panel uses NumPy and does not invoke the native CellCircuit runtime. Experts and two-node graph are specified in advance. Experts train on eight users, the router fits on four new users, best-single selection uses four additional users, and final evaluation uses twelve different users. A strong fixed cue scheduler, pooled head, flat mean, random router and message ablations remain in the comparison.", "",
              "| Policy | Final accuracy | Utility at assumed 0 ms RTT | Utility at assumed 50 ms RTT | Head calls | Numeric payload bytes |",
              "|---|---:|---:|---:|---:|---:|"]
    for method in dict.fromkeys(r["method"] for r in routing):
        zero = [r for r in routing if r["method"] == method and r["rtt_ms_assumption"] == 0]
        high = [r for r in routing if r["method"] == method and r["rtt_ms_assumption"] == 50]
        lines.append(f"| {method} | {interval([r['accuracy'] for r in zero])} | {interval([r['useful_utility_scenario'] for r in zero])} | {interval([r['useful_utility_scenario'] for r in high])} | {zero[0]['head_calls']} | {zero[0]['numeric_payload_bytes_estimate']} |")
    lines += ["", "Latency is an explicit scenario, not an observed network measurement: each remote expert call takes RTT+0.2 ms, calls run in parallel, the learned router adds 0.1 ms, and a local pooled head takes 0.2 ms. Utility subtracts 0.002 per latency millisecond. Numeric payload estimates omit protocol and security costs. Therefore the table identifies a conditional communication tradeoff and cannot establish production throughput or a token reward rate.", "",
              "Exact expert duplication changes neither outputs nor accuracy while increasing calls and traffic. Shuffled and removed-message ablations test dependence on outputs inside this fixed graph; they do not show spontaneous topology discovery or causal usefulness of an unobserved real-world circuit.", "",
              "## Representation counterexample", "",
              f"For paired identical observable features with opposing hidden-task targets, the fixed-basis affine MSE is {interval([r['fixed_basis_mse'] for r in misspec])}; the conditional-information lower bound is identical. Adding the observable task×feature interaction yields {interval([r['task_interaction_feature_mse'] for r in misspec])} on the paired construction.", "",
              "This is an algebraic information-loss counterexample, not heldout task performance. Neither direct weight editing, RLS nor better optimization can infer an omitted variable from identical inputs. New task information/features or a representational update is necessary.", "",
              "## Remaining limitations", "",
              "This run closes a bounded native numerical fitting/aggregation check and a reproducible research benchmark. It does not close real third-party capture composition, teacher/source authorization, private evaluation infrastructure, Sybil-resistant credit, autonomous cell birth/split/topology learning, continual backbone representation learning, cross-model latent alignment, WAN coordination or an independent foundation-model capability claim. No production selection, learning permission, reward or model publication is granted by these files.", ""]
    (output / "RESULTS.md").write_text("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seeds", default=",".join(map(str, SEEDS)))
    parser.add_argument("--native-bin", type=Path)
    args = parser.parse_args()
    seeds = [int(item) for item in args.seeds.split(",")]
    if not seeds or len(set(seeds)) != len(seeds):
        parser.error("provide distinct seeds")
    args.output.mkdir(parents=True, exist_ok=False)
    native_bin = args.native_bin.resolve() if args.native_bin else None
    if native_bin and not native_bin.is_file():
        parser.error("native binary does not exist")
    protocol = {**PROTOCOL, "seeds": seeds}
    (args.output / "protocol.json").write_text(json.dumps(protocol, indent=2) + "\n")
    environment = {"python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
                   "platform": platform.platform(), "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                   "native_binary_sha256": hashlib.sha256(native_bin.read_bytes()).hexdigest() if native_bin else None,
                   "native_binary_path": str(native_bin) if native_bin else None,
                   "utc_started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                   "blas_before_limit": threadpool_info(), "blas_thread_limit": 1}
    (args.output / "environment.json").write_text(json.dumps(environment, indent=2) + "\n")
    solvers, solver_users, scaling, routing, routing_users, misspec, details, native = [], [], [], [], [], [], [], []
    start = time.perf_counter()
    with threadpool_limits(limits=1):
        for seed in seeds:
            s, su, sc, sd = solver_panel(seed, native_bin, args.output)
            r, ru, rd = routing_panel(seed)
            m = misspecification_panel(seed)
            solvers.extend(s); solver_users.extend(su); scaling.extend(sc)
            routing.extend(r); routing_users.extend(ru); misspec.append(m)
            details.append({"seed": seed, "solver": sd, "routing": rd, "misspecification": m})
            if sd["native"]:
                native.append(sd["native"])
            print(json.dumps({"seed": seed, "elapsed_seconds": time.perf_counter() - start,
                              "pooled_test_mse": s[0]["test_mse"], "native": bool(sd["native"])}), flush=True)
    for name, rows in (("solver_seed", solvers), ("solver_user", solver_users), ("scaling_seed", scaling),
                       ("routing_seed", routing), ("routing_user", routing_users),
                       ("misspecification_seed", misspec), ("native_seed", native)):
        write_csv(args.output / f"{name}.csv", rows)
    (args.output / "raw_per_seed.json").write_text(json.dumps(details, indent=2, allow_nan=False) + "\n")
    create_report(args.output, seeds, solvers, scaling, routing, misspec, details, native)
    environment["wall_seconds"] = time.perf_counter() - start
    environment["utc_finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    (args.output / "environment.json").write_text(json.dumps(environment, indent=2) + "\n")


if __name__ == "__main__":
    main()
