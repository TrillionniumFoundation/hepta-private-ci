"""Fixed R3 weighted fits, exact signed arithmetic, and prespecified summaries."""
from datetime import datetime, timedelta
from itertools import product
import statistics
import time

import numpy as np

from adapter import Q


FACTORS = tuple(product(range(2), repeat=4))


def condition(bits):
    return "_".join(f"{name}{value}" for name, value in zip("snpc", bits))


def weighted_ridge(features, center, scale, targets, variance):
    design = np.column_stack((features, np.ones(len(features))))
    penalty = np.eye(design.shape[1])
    penalty[-1, -1] = 0
    weights, condition_numbers = [], []
    for h in range(targets.shape[1]):
        omega = scale ** 2 / variance[h]
        target = (targets[:, h] - center) / scale
        gram = design.T @ (omega[:, None] * design) + penalty
        theta = np.linalg.solve(gram, design.T @ (omega * target))
        weights.append(theta)
        condition_numbers.append(float(np.linalg.cond(gram)))
    result = np.array(weights)
    if not np.isfinite(result).all() or np.any(np.abs(result) > 8):
        raise ValueError(f"one fitted R3 arm exceeds finite [-8,8]; maximum absolute coefficient={np.max(np.abs(result))!r}")
    return result, condition_numbers


def integer_reference(weights, inputs):
    answer = []
    for row in inputs.tolist():
        scores = []
        for head in weights.tolist():
            total = head[-1] * Q + sum(a * b for a, b in zip(head[:-1], row))
            value, remainder = divmod(total, Q)
            scores.append(value + int(2 * remainder > Q or
                                      (2 * remainder == Q and value % 2)))
        answer.append(scores)
    return np.array(answer, dtype=np.int64)


def native_forward(reader, weights, features):
    wq = np.rint(weights * Q).astype(np.int64)
    xq = np.rint(features * Q).astype(np.int64)
    wl = wq.tolist()
    before = reader.calls
    actual = np.concatenate([np.array(reader.scores(wl, xq[i:i + 1024].tolist()), dtype=np.int64)
                             for i in range(0, len(xq), 1024)])
    expected = integer_reference(wq, xq)
    if not np.array_equal(actual, expected):
        raise AssertionError("R3 native scores differ from the exact integer reference")
    floating = features @ weights[:, :-1].T + weights[:, -1]
    error = float(np.max(np.abs(actual / Q - floating)))
    d = features.shape[1]
    bound = (9 * d + 2) / (2 * Q) + d / (4 * Q * Q)
    if error > bound + 1e-12:
        raise AssertionError("R3 forward exceeds the one-quantization error bound")
    return actual, floating, {"scalar_outputs": int(actual.size), "native_calls": reader.calls - before,
                              "max_absolute_error": error, "one_quantization_bound": bound,
                              "all_integer_outputs_equal": True}


def measures(prediction, truth, variance):
    residual = prediction - truth
    mse = np.mean(residual ** 2, axis=0)
    bias = np.mean(residual, axis=0)
    return {"normalized_mse": float(np.mean(mse / variance)),
            "per_head_normalized_mse": (mse / variance).tolist(),
            "rmse_source_units": np.sqrt(mse).tolist(),
            "mae_source_units": np.mean(np.abs(residual), axis=0).tolist(),
            "mean_error_source_units": bias.tolist(),
            "squared_mean_error": (bias ** 2).tolist(),
            "centered_mse_source_units": np.mean((residual - bias) ** 2, axis=0).tolist()}


def iso_week(seconds):
    stamp = datetime(1970, 1, 1) + timedelta(seconds=int(seconds))
    year, week, _ = stamp.isocalendar()
    return f"{year}-W{week:02d}"


def contrasts(scores):
    losses = {bits: scores[condition(bits)]["normalized_mse"] for bits in FACTORS}
    main = {}
    for axis, name in enumerate("SNPC"):
        pairs = [(bits, tuple(1 if j == axis else value for j, value in enumerate(bits)))
                 for bits in FACTORS if bits[axis] == 0]
        main[name] = statistics.mean(losses[one] - losses[zero] for zero, one in pairs)
    interaction = {}
    for a, b in ((0, 1), (1, 2), (2, 3)):
        differences = []
        for bits in FACTORS:
            if bits[a] or bits[b]:
                continue
            def value(va, vb):
                changed = list(bits)
                changed[a], changed[b] = va, vb
                return losses[tuple(changed)]
            differences.append(value(1, 1) - value(1, 0) - value(0, 1) + value(0, 0))
        interaction[f"{'SNPC'[a]}x{'SNPC'[b]}"] = statistics.mean(differences)
    return {"main_effect_one_minus_zero": main,
            "difference_in_differences": interaction}


def final_report(predictions, truth, variance, low, high, endpoint_clock, selected_candidate, selected_baseline):
    scores = {name: measures(pred, truth, variance) for name, pred in predictions.items()}
    candidate, baseline = predictions[selected_candidate], predictions[selected_baseline]
    paired = np.mean(((candidate - truth) ** 2 - (baseline - truth) ** 2) / variance, axis=1)
    labels = np.array([iso_week(stamp) for stamp in endpoint_clock])
    weekly = []
    for week in sorted(set(labels)):
        mask = labels == week
        condition_scores = {condition(bits): measures(predictions[condition(bits)][mask], truth[mask], variance)
                            for bits in FACTORS}
        head_difference = np.mean(((candidate[mask] - truth[mask]) ** 2 -
                                   (baseline[mask] - truth[mask]) ** 2) / variance, axis=0)
        weekly.append({"week": week, "windows": int(np.sum(mask)),
                       "candidate_minus_baseline_nmse": float(np.mean(paired[mask])),
                       "per_head_candidate_minus_baseline_nmse": head_difference.tolist(),
                       "factorial_contrasts": contrasts(condition_scores)})
    clipping = {}
    for s, n, p in product(range(2), repeat=3):
        raw = predictions[condition((s, n, p, 0))]
        clipped = predictions[condition((s, n, p, 1))]
        delta = (clipped - truth) ** 2 - (raw - truth) ** 2
        identity = (clipped - raw) * (clipped + raw - 2 * truth)
        discrepancy = float(np.max(np.abs(delta - identity)))
        clipping[condition((s, n, p, 0))] = {
            "negative_raw_predictions_per_head": np.sum(raw < 0, axis=0).tolist(),
            "clipped_low_per_head": np.sum(raw < low, axis=0).tolist(),
            "clipped_high_per_head": np.sum(raw > high, axis=0).tolist(),
            "paired_clip_minus_raw_nmse": float(np.mean(np.mean(delta, axis=0) / variance)),
            "float64_loss_identity_max_discrepancy": discrepancy}
    below, above = np.maximum(low - truth, 0), np.maximum(truth - high, 0)
    outside = below + above
    selected_delta = scores[selected_candidate]["normalized_mse"] - scores[selected_baseline]["normalized_mse"]
    candidate_heads = np.array(scores[selected_candidate]["per_head_normalized_mse"])
    baseline_heads = np.array(scores[selected_baseline]["per_head_normalized_mse"])
    return {"scores": scores, "factorial_contrasts": contrasts(scores), "weekly_paired": weekly,
            "weekly_direction_counts": {"candidate_better": sum(w["candidate_minus_baseline_nmse"] < 0 for w in weekly),
                                        "tie": sum(w["candidate_minus_baseline_nmse"] == 0 for w in weekly),
                                        "candidate_worse": sum(w["candidate_minus_baseline_nmse"] > 0 for w in weekly)},
            "candidate_minus_baseline_nmse": selected_delta,
            "prespecified_source_development_positive": bool(selected_delta < 0 and np.all(candidate_heads <= baseline_heads)),
            "clipping_pairs": clipping,
            "target_below_fit_range_per_head": np.sum(truth < low, axis=0).tolist(),
            "target_above_fit_range_per_head": np.sum(truth > high, axis=0).tolist(),
            "target_outside_distance_max_per_head": np.max(outside, axis=0).tolist(),
            "target_below_distance_max_per_head": np.max(below, axis=0).tolist(),
            "target_above_distance_max_per_head": np.max(above, axis=0).tolist(),
            "target_below_distance_sum_per_head": np.sum(below, axis=0).tolist(),
            "target_above_distance_sum_per_head": np.sum(above, axis=0).tolist(),
            "clipped_class_per_head_structural_nmse_lower_bound": (np.mean(outside ** 2, axis=0) / variance).tolist(),
            "clipped_class_structural_nmse_lower_bound": float(np.mean(np.mean(outside ** 2, axis=0) / variance)),
            "independent_project_unseen_confirmation": False}


def forward_benchmark(reader, weights, features):
    xq = np.rint(features[:128] * Q).astype(np.int64)
    wq = np.rint(weights * Q).astype(np.int64)
    wl, xl = wq.tolist(), xq.tolist()
    wf, xf = wq / Q, xq / Q
    batch = lambda: reader.scores(wl, xl)
    scalar = lambda: [[reader.scores([head], [row])[0][0] for head in wl] for row in xl]
    numpy = lambda: xf @ wf[:, :-1].T + wf[:, -1]
    before = reader.calls
    if batch() != scalar():
        raise AssertionError("R3 benchmark batch and scalar differ")
    correctness_calls = reader.calls - before
    result = {}
    for name, fn in (("batch_native", batch), ("scalar_native", scalar), ("numpy_float64", numpy)):
        warm_before = reader.calls
        fn()
        warm_calls = reader.calls - warm_before
        before = reader.calls
        samples = []
        for _ in range(5):
            start = time.perf_counter_ns()
            fn()
            samples.append(time.perf_counter_ns() - start)
        result[name] = {"ns": samples, "median_ns": statistics.median(samples),
                        "warmup_native_calls": warm_calls, "timed_native_calls": reader.calls - before}
    return {"rows": len(xq), "features": xq.shape[1], "heads": len(wq),
            "correctness_native_calls": correctness_calls, "timings": result,
            "scope": "quantized-matrix forward only; streaming costs reported separately"}
