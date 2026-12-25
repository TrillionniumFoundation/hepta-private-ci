"""R5 two-arm fit/selection/freeze/final sequence; invoked only by the guarded driver."""
from datetime import datetime, timezone
import json
import time

import numpy as np

from adapter import Q
import experiment_metro_r3 as io
from metro_analysis import forward_benchmark, measures, native_forward, weighted_ridge
from metro_r5_analysis import checked_forward, final_report, same_width_check, weekly_one_hot
from metro_r5_recovery import verify_recovery
from metro_r5_state import ARMS
from metro_r5_streaming import replay, streaming_benchmark, weekly_benchmark
from metro_state import fit_statistics


def scientific_run(rows, clock, bounds, ends, args, out, reader, progress, timings, started):
    stats = fit_statistics(rows[:bounds["fit"][1]])
    if not args.synthetic_fixture and stats["keep"] != [0, 1, 3, 4]:
        raise ValueError("R5 real-data fit column selection changed")
    target_fit = np.column_stack([rows[ends["fit"] + h, 4] for h in (1, 6)])
    variance = target_fit.var(axis=0)
    if np.any(variance <= 0):
        raise ValueError("R5 fit target variance must be positive")
    low, high = target_fit.min(axis=0), target_fit.max(axis=0)
    checkpoint = int(ends["selection"][len(ends["selection"]) // 2])
    matrices, prefix, input_checks = {}, {}, {}
    tick = time.perf_counter()
    for arm in ARMS:
        matrices[arm] = {part: replay(rows, clock, limits, ends[part], arm, stats,
            checkpoint=checkpoint if part == "selection" else None) for part, limits in bounds.items()}
        input_checks[arm] = {part: data["diagnostics"] for part, data in matrices[arm].items()}
        changed = rows.copy()
        changed[checkpoint + 1:bounds["selection"][1]] += 1_000_000
        altered = replay(changed, clock, bounds["selection"], ends["selection"], arm, stats)
        before = ends["selection"] <= checkpoint
        if any(altered[key][before].tobytes() != matrices[arm]["selection"][key][before].tobytes()
               for key in ("features", "anchor", "scale", "raw_y")):
            raise AssertionError("R5 future mutation changed its causal prefix")
        matrices[arm]["altered_prefix_features"] = altered["features"][before].copy()
        prefix[arm] = {"checkpoint": checkpoint, "prefix_endpoints": int(np.sum(before)),
                       "future_inputs_changed": True, "float_features_units_and_raw_y_bitwise_equal": True}
    same_inputs = {part: same_width_check(matrices["A"][part], matrices["B"][part], stats) for part in bounds}
    timings["feature_replay_prefix_and_same_width_seconds"] = time.perf_counter() - tick
    predictions = {part: {"previous_week": np.column_stack([rows[endpoint + h - 168, 4] for h in (1, 6)])}
                   for part, endpoint in ends.items()}
    floating = {part: {} for part in bounds}
    fits, native, numeric, one_hot = {}, {}, {}, {}
    tick = time.perf_counter()
    progress["fit_started"] = True
    for arm in ARMS:
        progress["fitting_arm"] = arm
        data = matrices[arm]["fit"]
        weights, conditions = weighted_ridge(data["features"], data["anchor"], data["scale"], target_fit, variance)
        fits[arm] = {"weights": weights.tolist(), "weights_q24": np.rint(weights * Q).astype(np.int64).tolist(),
                     "gram_condition_numbers": conditions, "max_abs_coefficient": float(np.max(np.abs(weights)))}
        progress["completed_model_fits"] = list(fits)
    progress.pop("fitting_arm", None)
    progress["completed_head_solves"] = 2 * len(fits)
    timings["two_dual_head_fits_four_solves_seconds"] = time.perf_counter() - tick
    io.save(out / "fit.json", {"statistics": stats, "fit_target_variance": variance,
        "fit_target_min": low, "fit_target_max": high, "models": fits,
        "dual_head_models": 2, "linear_solves": 4, "lambda": 1, "intercept_penalized": False})
    tick = time.perf_counter()
    for arm in ARMS:
        weights = np.asarray(fits[arm]["weights"])
        native[arm], numeric[arm] = {}, {}
        for part in bounds:
            scores, raw, reference, check = checked_forward(reader, weights, matrices[arm][part])
            native[arm][part], predictions[part][arm], floating[part][arm] = scores, raw, reference
            numeric[arm][part] = check
        altered_scores, _, check = native_forward(reader, weights, matrices[arm]["altered_prefix_features"])
        if altered_scores.tobytes() != native[arm]["selection"][:len(altered_scores)].tobytes():
            raise AssertionError("R5 future mutation changed the frozen model's native prefix")
        prefix[arm]["native_prefix"] = {**check, "same_frozen_model_scores": True}
    for part in bounds:
        one_hot[part] = weekly_one_hot(reader, matrices["B"][part], predictions[part]["previous_week"], stats)
    timings["native_oracles_units_and_one_hot_seconds"] = time.perf_counter() - tick
    selection_truth = np.column_stack([rows[ends["selection"] + h, 4] for h in (1, 6)])
    scores = {name: measures(value, selection_truth, variance) for name, value in predictions["selection"].items()}
    candidate = min(ARMS, key=lambda name: scores[name]["normalized_mse"])
    adopted = min(("previous_week", *ARMS), key=lambda name: scores[name]["normalized_mse"])
    selection = {"candidate": candidate, "baseline": "previous_week", "adopted": adopted,
                 "tie_order": ["previous_week", *ARMS], "scores": scores}
    progress["selection_scored"] = True
    io.save(out / "selection.json", selection)
    bootstrap = {"native": str(args.native), "image_sha256": reader.image_sha256,
                 "process_image_sha256": args.process_image_sha256,
                 "source_manifest": str(args.source_manifest),
                 "expected_manifest_sha256": args.expected_manifest_sha256}
    recovery, costs = {}, {}
    tick = time.perf_counter()
    for arm in ARMS:
        data, weights = matrices[arm]["selection"], np.asarray(fits[arm]["weights"])
        recovery[arm] = verify_recovery(out / f"recovery_{arm}", rows, clock, bounds["selection"],
            ends["selection"], checkpoint, data, weights, native[arm]["selection"],
            predictions["selection"][arm], bootstrap)
        costs[arm] = {"forward": forward_benchmark(reader, weights, data["features"]),
            "complete_stream": streaming_benchmark(rows, clock, bounds["selection"], ends["selection"],
                arm, stats, weights, reader, native[arm]["selection"], predictions["selection"][arm])}
    timings["all_recovery_and_model_cost_checks_seconds"] = time.perf_counter() - tick
    tick = time.perf_counter()
    costs["previous_week"] = weekly_benchmark(rows, clock, bounds["selection"], ends["selection"],
                                              predictions["selection"]["previous_week"])
    timings["weekly_baseline_cost_checks_seconds"] = time.perf_counter() - tick
    io.save(out / "checks.json", {"inputs": input_checks, "same_width": same_inputs,
        "prefix": prefix, "numeric": numeric, "one_hot_reachability": one_hot, "recovery": recovery})
    io.save(out / "costs.json", costs)
    tick = time.perf_counter()
    payload = {f"{part}__{name}": value for part, group in predictions.items() for name, value in group.items()}
    payload.update({f"float__{part}__{name}": value for part, group in floating.items() for name, value in group.items()})
    payload.update({f"native__{part}__{name}": value for name, group in native.items() for part, value in group.items()})
    io.save_npz(out / "predictions.npz", **payload)
    protected = ("source_identity.json", "fit.json", "selection.json", "indices.npz", "predictions.npz", "checks.json", "costs.json")
    frozen = {name: io.artifact_digest(out / name) for name in protected}
    io.save(out / "predictions_frozen.json", frozen)
    timings["prediction_artifact_write_and_hash_seconds"] = time.perf_counter() - tick
    tick = time.perf_counter()
    with (out / "FINAL_SCORE_ONCE.json").open("x") as marker:
        json.dump({"frozen_files": frozen, "started_utc": datetime.now(timezone.utc).isoformat()}, marker, sort_keys=True)
    timings["exclusive_marker_write_seconds"] = time.perf_counter() - tick
    progress["final_scoring_started"] = True
    truth = np.column_stack([rows[ends["final"] + h, 4] for h in (1, 6)])
    progress["final_target_array_constructed"] = True
    tick = time.perf_counter()
    report = final_report(predictions["final"], floating["final"], truth, variance, low, high,
                          clock[ends["final"]], selection)
    progress["final_scored"] = True
    timings["final_scoring_seconds"] = time.perf_counter() - tick
    io.save(out / "final.json", report)
    final_digest = io.artifact_digest(out / "final.json")
    timings["parent_result_write_compress_hash_seconds_before_summary"] = io._ARTIFACT_IO_SECONDS
    io.save(out / "run.json", {**progress, "outcome": "completed", "counts": {k: len(v) for k, v in ends.items()},
        "selection": {key: selection[key] for key in ("candidate", "baseline", "adopted")},
        "native_calls_parent": reader.calls,
        "native_calls_recovery_children": sum(x["child"]["native_calls"] for x in recovery.values()),
        "timings": timings, "total_seconds": time.perf_counter() - started,
        "frozen_files": frozen, "final_sha256": final_digest,
        "io_scope": "parent io helper totals exclude final summary and marker; marker separately timed; recovery all I/O included in recovery scope"})
    return 0
