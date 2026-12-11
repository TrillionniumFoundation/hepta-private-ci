"""Frozen HCSN message interventions; no fitting or source modification."""

import time

START_WALL = time.perf_counter()
START_CPU = time.process_time()

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import traceback

import numpy as np
from threadpoolctl import threadpool_info

SEEDS = (65201, 65203, 65209)
CONDITIONS = ("zero_cross", "mean_cross", "permuted_cross")
F32 = np.float32


def deadline():
    if time.perf_counter() - START_WALL > 55:
        raise TimeoutError("55-second diagnostic stop; preserve partial results")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def same_bits(actual, expected, label):
    passed = (
        actual.dtype == expected.dtype
        and actual.shape == expected.shape
        and actual.tobytes(order="C") == expected.tobytes(order="C")
    )
    if not passed:
        details = {
            "label": label,
            "actual_shape": actual.shape,
            "expected_shape": expected.shape,
            "actual_dtype": str(actual.dtype),
            "expected_dtype": str(expected.dtype),
        }
        if actual.shape == expected.shape:
            details["maximum_absolute_difference"] = float(
                np.max(np.abs(actual.astype(float) - expected.astype(float)))
            )
        raise AssertionError(json.dumps(details))


def feedback(messages, recurrent, condition, mean=None, permutation=None):
    """Change only cross-Cell message values; preserve the full GEMM shape."""
    batch = len(messages)
    if condition == "original":
        cross = messages.copy()
    elif condition == "zero_cross":
        cross = np.zeros_like(messages)
    elif condition == "mean_cross":
        cross = np.broadcast_to(mean, messages.shape).copy()
    elif condition == "permuted_cross":
        cross = np.empty_like(messages)
        for sender in range(8):
            cols = slice(3 * sender, 3 * sender + 3)
            cross[:, cols] = messages[permutation[sender], cols]
    else:
        raise ValueError(condition)
    result = np.empty((batch, 8), dtype=np.float32)
    for receiver in range(8):
        supplied = cross.copy()
        cols = slice(3 * receiver, 3 * receiver + 3)
        supplied[:, cols] = messages[:, cols]
        result[:, receiver] = (supplied @ recurrent.T)[:, receiver]
    return result


def forward_condition(
    model, params, x, condition, mean=None, permutation=None, retain_messages=False
):
    """Original FP32 state evolution with an explicit message intervention."""
    require32(observations=x, **params)
    state = model.initial(len(x))
    mass_error, minimum = 0.0, 0.0
    messages, invariants = [], []
    for t in range(x.shape[1]):
        deadline()
        y = (state @ model.features).reshape(len(x), -1)
        if retain_messages:
            messages.append(y.copy())
        raw = (
            x[:, t] @ params["input"].T
            + params["bias"]
            + feedback(y, params["recurrent"], condition, mean, permutation)
        )
        u = F32(30) * np.tanh(raw / F32(30))
        require32(raw=raw, drive=u, recurrent_features=y)
        state = model.step32(state, u)
        if not np.all(np.isfinite(state)):
            raise ArithmeticError("nonfinite state")
        drift = float(np.max(abs(state.sum(-1) - F32(1))))
        floor = float(state.min())
        mass_error, minimum = max(mass_error, drift), min(minimum, floor)
        invariants.append((drift, floor))
        if drift > 1e-4 or floor < -1e-7:
            raise ArithmeticError("original probability invariant failed")
    features = (state @ model.features).reshape(len(x), -1)
    require32(final_state=state, features=features)
    if not np.all(np.isfinite(features)):
        raise ArithmeticError("nonfinite features")
    return {
        "features": features,
        "final_state": state,
        "mass_error": mass_error,
        "minimum_state": minimum,
        "invariant_trace": np.asarray(invariants),
        "messages": np.asarray(messages) if retain_messages else None,
    }


def readout(result, candidate):
    normalized = (result["features"] - candidate["center32"]) / candidate["scale32"]
    weights = np.r_[candidate["readout"], candidate["offset"]]
    prediction = normalized @ weights[:-1] + weights[-1]
    require32(normalized=normalized, prediction=prediction)
    if not np.all(np.isfinite(prediction)):
        raise ArithmeticError("nonfinite final prediction")
    return normalized, prediction


def save_condition(
    output,
    seed,
    condition,
    result,
    normalized,
    prediction,
    target,
    baseline,
    forward_seconds,
    readout_seconds,
):
    started = time.perf_counter()
    name = f"{seed}_{condition}.npz"
    error = prediction.astype(np.float64) - target
    base_error = baseline.astype(np.float64) - target
    np.savez_compressed(
        output / name,
        prediction32=prediction,
        target64=target,
        raw_features32=result["features"],
        normalized_features32=normalized,
        final_state32=result["final_state"],
        invariant_trace=result["invariant_trace"],
        paired_squared_error_difference=error * error - base_error * base_error,
    )
    row = {
        "seed": seed,
        "condition": condition,
        "episodes": len(target),
        "mse": float(np.mean(error * error)),
        "paired_mse_change": float(np.mean(error * error - base_error * base_error)),
        "prediction_difference_linf": float(
            np.max(abs(prediction.astype(float) - baseline))
        ),
        "mass_error": result["mass_error"],
        "minimum_state": result["minimum_state"],
        "forward_seconds": forward_seconds,
        "readout_seconds": readout_seconds,
        "artifact": name,
        "artifact_sha256": sha(output / name),
    }
    row["scoring_serialization_hash_seconds"] = time.perf_counter() - started
    return row


def run(input_root, output):
    global require32
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    result = {
        "schema": "hepta.hcsn-frozen-message-diagnostic.v1",
        "status": "running",
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "posthoc_original_validation": True,
        "fresh_evaluation": False,
        "fit_calls": 0,
        "gradient_calls": 0,
        "external_calls": 0,
        "train_label_arrays_decoded": False,
        "test_arrays_decoded": False,
        "baseline_gates": [],
        "records": [],
        "artifacts": [],
        "timing": {"imports_before_run_seconds": time.perf_counter() - START_WALL},
        "runtime": {
            "python": sys.version,
            "numpy": np.__version__,
            "platform": platform.platform(),
            "threadpools": threadpool_info(),
            "thread_environment": {
                k: os.environ.get(k)
                for k in (
                    "OPENBLAS_NUM_THREADS",
                    "OMP_NUM_THREADS",
                    "MKL_NUM_THREADS",
                    "NUMEXPR_NUM_THREADS",
                    "BLIS_NUM_THREADS",
                )
            },
        },
    }
    seal = json.loads((output / "SOURCE_SEAL.json").read_text())
    result["source_seal_sha256"] = sha(output / "SOURCE_SEAL.json")
    try:
        if any(pool["num_threads"] != 1 for pool in threadpool_info()):
            raise ValueError("numerical thread pool must contain exactly one thread")
        t = time.perf_counter()
        for row in seal["files"]:
            if sha(row["path"]) != row["sha256"]:
                raise ValueError(
                    "source/input changed before execution: " + row["path"]
                )
        result["timing"]["initial_hash_seconds"] = time.perf_counter() - t
        root = input_root / "qualification/hcsn_continuation_20261205/dynamic_network"
        sys.path[:0] = [str(root), str(root / "deployment_precision")]
        t = time.perf_counter()
        from backend import Network32, require32 as original_require32

        require32 = original_require32
        result["timing"]["upstream_import_seconds"] = time.perf_counter() - t
        result["runtime"]["threadpools_after_upstream_imports"] = threadpool_info()
        if any(pool["num_threads"] != 1 for pool in threadpool_info()):
            raise ValueError("upstream numerical thread pool must contain one thread")
        saved = root / "standardized_fp32_readout/fp32_run"
        items = {}
        for seed in SEEDS:
            deadline()
            result["current_stage"] = {"seed": seed, "phase": "baseline"}
            t = time.perf_counter()
            with np.load(
                saved / f"{seed}_hcsn_standardized_fp32.npz", allow_pickle=False
            ) as z:
                candidate = {k: z[k].copy() for k in z.files}
            with np.load(root / f"task_run/data_{seed}.npz", allow_pickle=False) as z:
                train_x = z["train_x"].astype(np.float32)
                validation_x = z["validation_x"].astype(np.float32)
                target = z["validation_y"].copy()
            with np.load(
                saved / f"{seed}_hcsn_fit_arrays.npz", allow_pickle=False
            ) as z:
                index = int(z["selected_grid_index"])
                expected = {
                    k: z[k].copy()
                    for k in (
                        "raw_train_features32",
                        "raw_validation_features32",
                        "normalized_validation_features32",
                        "center32",
                        "scale32",
                    )
                }
                expected["prediction"] = z["grid_validation_prediction32"][index].copy()
                expected["head"] = z["grid_weights32"][index].copy()
            load_seconds = time.perf_counter() - t
            require32(**candidate)
            same_bits(
                np.r_[candidate["readout"], candidate["offset"]],
                expected["head"],
                "selected head",
            )
            for key in ("center32", "scale32"):
                same_bits(candidate[key], expected[key], key)
            params = {k: candidate[k] for k in ("input", "bias", "recurrent")}
            params.update(
                readout=np.zeros(24, dtype=np.float32),
                offset=np.zeros(1, dtype=np.float32),
            )
            t = time.perf_counter()
            model = Network32("hcsn")
            setup_seconds = time.perf_counter() - t
            t = time.perf_counter()
            train = forward_condition(
                model, params, train_x, "original", retain_messages=True
            )
            train_seconds = time.perf_counter() - t
            t = time.perf_counter()
            train_gate_name = f"{seed}_train_gate_arrays.npz"
            np.savez_compressed(
                output / train_gate_name,
                observed_features32=train["features"],
                expected_features32=expected["raw_train_features32"],
                invariant_trace=train["invariant_trace"],
            )
            train_gate_serialization_seconds = time.perf_counter() - t
            result["artifacts"].append(
                {"path": train_gate_name, "sha256": sha(output / train_gate_name)}
            )
            same_bits(
                train["features"],
                expected["raw_train_features32"],
                f"{seed} train features",
            )
            t = time.perf_counter()
            mean64 = train["messages"].astype(np.float64).mean(axis=(0, 1))
            mean32 = mean64.astype(np.float32)
            permutations = np.empty((8, 64), dtype=np.int64)
            for sender in range(8):
                cycle = np.random.default_rng(seed + 772000 + sender).permutation(64)
                permutations[sender, cycle] = np.roll(cycle, 1)
            if np.any(permutations == np.arange(64)):
                raise AssertionError("permutation must be a derangement")
            mean_seconds = time.perf_counter() - t
            t = time.perf_counter()
            reference = model.forward(params, validation_x)
            reference_seconds = time.perf_counter() - t
            t = time.perf_counter()
            observed = forward_condition(model, params, validation_x, "original")
            forward_seconds = time.perf_counter() - t
            t = time.perf_counter()
            normalized, prediction = readout(observed, candidate)
            readout_seconds = time.perf_counter() - t
            baseline_name = f"{seed}_baseline_gate_arrays.npz"
            t = time.perf_counter()
            np.savez_compressed(
                output / baseline_name,
                observed_train_features32=train["features"],
                expected_train_features32=expected["raw_train_features32"],
                reference_features32=reference["features"],
                observed_features32=observed["features"],
                expected_features32=expected["raw_validation_features32"],
                observed_normalized32=normalized,
                expected_normalized32=expected["normalized_validation_features32"],
                observed_prediction32=prediction,
                expected_prediction32=expected["prediction"],
            )
            baseline_serialization_seconds = time.perf_counter() - t
            result["artifacts"].append(
                {"path": baseline_name, "sha256": sha(output / baseline_name)}
            )
            for actual, wanted, label in (
                (
                    observed["features"],
                    reference["features"],
                    "instrumentation vs original backend",
                ),
                (
                    observed["features"],
                    expected["raw_validation_features32"],
                    "saved validation features",
                ),
                (
                    normalized,
                    expected["normalized_validation_features32"],
                    "saved normalized features",
                ),
                (prediction, expected["prediction"], "saved selected predictions"),
            ):
                same_bits(actual, wanted, f"{seed} {label}")
            t = time.perf_counter()
            preprocessing_name = f"{seed}_preprocessing.npz"
            np.savez_compressed(
                output / preprocessing_name,
                train_messages32=train["messages"],
                train_mean64=mean64,
                train_mean32=mean32,
                permutations=permutations,
                train_final_features32=train["features"],
                train_invariant_trace=train["invariant_trace"],
            )
            preprocessing_seconds = time.perf_counter() - t
            result["artifacts"].append(
                {"path": preprocessing_name, "sha256": sha(output / preprocessing_name)}
            )
            result["baseline_gates"].append(
                {
                    "seed": seed,
                    "passed": True,
                    "load_seconds": load_seconds,
                    "geometry_seconds": setup_seconds,
                    "train_forward_seconds": train_seconds,
                    "train_gate_serialization_seconds": train_gate_serialization_seconds,
                    "mean_and_permutation_seconds": mean_seconds,
                    "original_backend_validation_seconds": reference_seconds,
                    "gate_serialization_seconds": baseline_serialization_seconds,
                    "preprocessing_serialization_seconds": preprocessing_seconds,
                }
            )
            row = save_condition(
                output,
                seed,
                "original",
                observed,
                normalized,
                prediction,
                target,
                prediction,
                forward_seconds,
                readout_seconds,
            )
            result["records"].append(row)
            items[seed] = (
                model,
                params,
                candidate,
                validation_x,
                target,
                mean32,
                permutations,
                prediction,
            )
            write_json(output / "RESULT.json", result)
        result["all_baselines_passed_before_interventions"] = True
        for index, seed in enumerate(SEEDS):
            model, params, candidate, x, target, mean32, permutations, baseline = items[
                seed
            ]
            for condition in CONDITIONS[index:] + CONDITIONS[:index]:
                deadline()
                result["current_stage"] = {"seed": seed, "phase": condition}
                t = time.perf_counter()
                observed = forward_condition(
                    model, params, x, condition, mean32, permutations
                )
                forward_seconds = time.perf_counter() - t
                t = time.perf_counter()
                normalized, prediction = readout(observed, candidate)
                readout_seconds = time.perf_counter() - t
                row = save_condition(
                    output,
                    seed,
                    condition,
                    observed,
                    normalized,
                    prediction,
                    target,
                    baseline,
                    forward_seconds,
                    readout_seconds,
                )
                result["records"].append(row)
                print(
                    json.dumps(
                        {
                            k: row[k]
                            for k in ("seed", "condition", "mse", "paired_mse_change")
                        }
                    ),
                    flush=True,
                )
                write_json(output / "RESULT.json", result)
        t = time.perf_counter()
        result["source_and_inputs_unchanged"] = all(
            sha(row["path"]) == row["sha256"] for row in seal["files"]
        )
        result["timing"]["final_hash_seconds"] = time.perf_counter() - t
        if not result["source_and_inputs_unchanged"]:
            raise ValueError("source/input changed during diagnostic")
        result["status"] = "passed"
        result["forward_counts"] = {
            "instrumented_train": 3,
            "instrumented_validation": 12,
            "unmodified_backend_validation": 3,
        }
    except Exception as error:
        result["status"] = "failed"
        result["failure"] = {
            "type": type(error).__name__,
            "message": str(error),
            "traceback": traceback.format_exc(),
        }
    result["timing"]["process_wall_seconds_before_final_result_write"] = (
        time.perf_counter() - START_WALL
    )
    result["timing"]["process_cpu_seconds_before_final_result_write"] = (
        time.process_time() - START_CPU
    )
    result["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    write_json(output / "RESULT.json", result)
    print(
        json.dumps(
            {
                "status": result["status"],
                "records": len(result["records"]),
                "timing": result["timing"],
            }
        ),
        flush=True,
    )
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(run(args.input_root.resolve(), args.output.resolve()))
