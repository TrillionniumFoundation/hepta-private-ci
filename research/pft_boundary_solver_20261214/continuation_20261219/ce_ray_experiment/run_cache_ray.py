"""Frozen TRAIN/CALIBRATION CE-ray diagnostics; no FINAL data or model execution."""

import argparse
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ce_ray"))
sys.path.insert(0, str(HERE.parent / "field_spd"))
from ce_ray import Ray, RayCell, RayObjective, minimize_ray
from curvature_gap import constrained_matrix_gap
from preservation_interval import preservation_interval


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def regular_input(path):
    path = Path(path)
    require(path.is_absolute(), "input paths must be absolute")
    require(not any(part.is_symlink() for part in (path, *path.parents)), "symlink inputs are forbidden; supply a verified regular target")
    require(path.is_file(), "input must be a regular file: " + str(path))
    return path


def real_array(value, shape, name):
    value = np.asarray(value)
    require(value.shape == tuple(shape), name + " has unexpected shape")
    require(value.dtype.kind in "fiu", name + " must be real numeric")
    require(bool(np.all(np.isfinite(value))), name + " must be finite")
    return value.astype(np.float64, copy=False)


def validated_arrays(training, calibration, candidate, dimensions):
    d = dimensions
    n, p, f, c, v = (d[k] for k in ("training_rows", "protected_training_rows", "features", "writable_classes", "vocabulary"))
    require(set(training) == {"hidden", "protected_hidden", "class_logits", "rest_logsumexp", "maximum_logits", "own_logits", "parent_nll", "parent_gradient", "classes", "labels"}, "unexpected TRAIN keys")
    require(set(calibration) == {"adaptation_hidden", "adaptation_logits", "protection_hidden", "protection_logits"}, "unexpected CALIBRATION keys")
    require(set(candidate) == {"delta", "classes"}, "unexpected direction keys")
    classes, labels = np.asarray(training["classes"]), np.asarray(training["labels"])
    require(classes.shape == (c,) and classes.dtype.kind in "iu", "invalid ordered class IDs")
    require(labels.shape == (n,) and labels.dtype.kind in "iu", "invalid full-vocabulary labels")
    require(np.array_equal(classes, np.unique(labels)), "classes must equal ordered unique training labels")
    require(bool(np.all((classes >= 0) & (classes < v))), "class outside vocabulary")
    require(np.asarray(candidate["classes"]).dtype.kind in "iu" and np.array_equal(candidate["classes"], classes), "direction class order mismatch")
    require(np.asarray(candidate["delta"]).dtype == np.dtype("float64"), "direction must be float64")
    shapes = {"hidden": (n, f), "protected_hidden": (p, f), "class_logits": (n, c), "rest_logsumexp": (n,), "maximum_logits": (n,), "own_logits": (n,), "parent_nll": (n,), "parent_gradient": (f, c)}
    train = {key: real_array(training[key], shape, key) for key, shape in shapes.items()}
    train.update(classes=classes.astype(np.int64, copy=False), labels=labels.astype(np.int64, copy=False))
    cal = {}
    for panel in ("adaptation", "protection"):
        rows = d[panel + "_calibration_rows"]
        for kind, columns in (("hidden", f), ("logits", v)):
            key = panel + "_" + kind
            cal[key] = real_array(calibration[key], (rows, columns), key)
    return train, cal, real_array(candidate["delta"], (f, c), "direction")


def logsumexp_rows(values):
    maximum = np.max(values, axis=1)
    return maximum + np.log(np.exp(values - maximum[:, None]).sum(axis=1))


def parent_nll_check(training):
    normalizer = np.logaddexp(logsumexp_rows(training["class_logits"]), training["rest_logsumexp"])
    difference = normalizer - training["own_logits"] - training["parent_nll"]
    maximum_error = float(np.max(np.abs(difference)))
    require(maximum_error <= 1e-10, "saved per-example parent NLL disagrees with reconstructed cache")
    return {"maximum_per_example_nll_error": maximum_error, "mean_nll_error": abs(float(difference.mean())), "per_example_tolerance": 1e-10}


def ridge_parameter(training, rho):
    hidden = training["hidden"]
    variance_scale = float(np.trace(hidden.T @ hidden / len(hidden)) / hidden.shape[1])
    require(variance_scale > 0, "training feature variance must be positive")
    return float(rho * variance_scale)


def objective_value(training, delta, ridge, beta):
    shift = training["hidden"] @ delta
    normalizer = np.logaddexp(logsumexp_rows(training["class_logits"] + shift), training["rest_logsumexp"])
    target = np.searchsorted(training["classes"], training["labels"])
    ce = float((normalizer - training["own_logits"] - shift[np.arange(len(target)), target]).mean())
    protected = training["protected_hidden"] @ delta
    penalty = float(0.5 * ridge * np.sum(delta * delta) + 0.5 * beta * np.sum(protected * protected) / len(protected))
    return {"regularized_ce": ce + penalty, "training_ce": ce, "penalty": penalty}


def objective_gradient(training, delta, ridge, beta):
    hidden, protected = training["hidden"], training["protected_hidden"]
    selected = training["class_logits"] + hidden @ delta
    normalizer = np.logaddexp(logsumexp_rows(selected), training["rest_logsumexp"])
    residual = np.exp(selected - normalizer[:, None])
    target = np.searchsorted(training["classes"], training["labels"])
    residual[np.arange(len(target)), target] -= 1.0
    return hidden.T @ residual / len(hidden) + ridge * delta + beta * (protected.T @ (protected @ delta)) / len(protected)


def quadratic_matrix(training, ridge, beta):
    protected = training["protected_hidden"]
    q = beta * (protected.T @ protected) / len(protected) + ridge * np.eye(protected.shape[1])
    require(np.array_equal(q, q.T), "Q must be exactly symmetric; no silent symmetrization")
    np.linalg.cholesky(q)
    return q


def checked_parent_gradient(training):
    gradient = objective_gradient(training, np.zeros_like(training["parent_gradient"]), 0.0, 0.0)
    error = float(np.linalg.norm(gradient - training["parent_gradient"]))
    tolerance = 1e-10 * max(1.0, float(np.linalg.norm(training["parent_gradient"])))
    require(error <= tolerance, "saved parent gradient disagrees with reconstructed cache")
    return gradient, error


def direct_proposal(training, calibration, candidate, protocol):
    wall, cpu = time.perf_counter(), time.process_time()
    training, _, _ = validated_arrays(training, calibration, candidate, protocol["dimensions"])
    parent_nll = parent_nll_check(training)
    gradient, gradient_error = checked_parent_gradient(training)
    ridge = ridge_parameter(training, protocol["rho"])
    q = quadratic_matrix(training, ridge, protocol["beta"])
    direction = -np.linalg.solve(q, gradient)
    require(bool(np.all(np.isfinite(direction))), "direct Q proposal is nonfinite")
    return {"delta": direction, "classes": training["classes"].copy()}, {
        "method": "D_Q = -solve(Q, parent_gradient); Q = lambda I + beta P.T P / M",
        "parent_nll_oracle": parent_nll, "parent_gradient_frobenius_error": gradient_error,
        "linear_residual_norm": float(np.linalg.norm(q @ direction + gradient)),
        "direction_norm": float(np.linalg.norm(direction)), "ridge": ridge,
        "wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu,
        "is_newton_direction": False, "calibration_used_to_choose_direction": False,
    }


def panel_metrics(hidden, parent_logits, delta, classes):
    shift = hidden @ delta
    changed = parent_logits.copy()
    changed[:, classes] += shift
    z0, z1 = logsumexp_rows(parent_logits), logsumexp_rows(changed)
    logz_change = z1 - z0
    p0 = np.exp(parent_logits[:, classes] - z0[:, None])
    p1 = np.exp(changed[:, classes] - z1[:, None])
    kl01 = logz_change - np.sum(p0 * shift, axis=1)
    kl10 = np.sum(p1 * shift, axis=1) - logz_change
    winner0, winner1 = np.argmax(parent_logits, axis=1), np.argmax(changed, axis=1)
    rows = np.arange(len(hidden))
    retained_logits = changed[rows, winner0].copy()
    changed[rows, winner0] = -np.inf
    margin = retained_logits - np.max(changed, axis=1)
    nll_worst = float(max(np.max(np.abs(logz_change)), np.max(np.abs(logz_change[:, None] - shift))))
    return {"rows": len(hidden), "vocabulary": parent_logits.shape[1], "labels_loaded": False,
            "target_nll": None, "target_accuracy": None,
            "top1_changes": int(np.count_nonzero(winner0 != winner1)),
            "minimum_parent_winner_margin": float(margin.min()),
            "kl_parent_to_candidate_mean": float(kl01.mean()), "kl_parent_to_candidate_max": float(kl01.max()),
            "kl_candidate_to_parent_mean": float(kl10.mean()), "kl_candidate_to_parent_max": float(kl10.max()),
            "maximum_logit_change": float(np.max(np.abs(shift))),
            "maximum_possible_target_nll_change": nll_worst}


def make_objective(training, direction, protocol, owners):
    ray = Ray(direction=direction, classes=training["classes"])
    train_shards = np.array_split(np.arange(len(training["hidden"])), owners)
    protected_shards = np.array_split(np.arange(len(training["protected_hidden"])), owners)
    cells = [RayCell.from_compressed(ray=ray, hidden=training["hidden"][indices],
             selected_parent_logits=training["class_logits"][indices],
             outside_logsumexp=training["rest_logsumexp"][indices],
             parent_target_logits=training["own_logits"][indices], labels=training["labels"][indices],
             protected_hidden=training["protected_hidden"][pindices], vocabulary=protocol["dimensions"]["vocabulary"])
             for indices, pindices in zip(train_shards, protected_shards)]
    return RayObjective(cells=cells, beta=protocol["beta"], ridge=ridge_parameter(training, protocol["rho"]))


def analyze(training, calibration, candidate, protocol, parent_rows=None):
    wall, cpu = time.perf_counter(), time.process_time()
    training, calibration, direction = validated_arrays(training, calibration, candidate, protocol["dimensions"])
    parent_nll = parent_nll_check(training)
    gradient0, gradient_error = checked_parent_gradient(training)
    ridge, beta = ridge_parameter(training, protocol["rho"]), protocol["beta"]
    interval = preservation_interval(calibration["protection_hidden"], calibration["protection_logits"],
                                     training["classes"], direction, epsilon=protocol["epsilon"], tau=protocol["tau"])
    result = {"complete": True, "numerical_solve_completed": False, "ridge": ridge,
              "preservation": interval, "parent_oracle": parent_nll,
              "gap_reference": {"parameter_shape": list(direction.shape),
                  "space": "unconstrained writable-head coordinates; all other vocabulary columns fixed",
                  "loss": "complete-vocabulary CE plus the fixed training regularizer",
                  "constraint_multipliers": "zero", "constrained_optimum_claim": False},
              "calibration_was_previously_exposed": True, "fresh_holdout_claim": False,
              "model_forward_performed": False, "deployment_claim": False}
    if not interval["feasible"]:
        result.update(failure="fixed preservation constraints infeasible; no relaxation or candidate", wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu)
        return result, None
    lower, upper = interval["interval"]
    partitions, reference = [], None
    for owners in protocol["owners"]:
        partition_wall, partition_cpu = time.perf_counter(), time.process_time()
        objective = make_objective(training, direction, protocol, owners)
        setup_wall = time.perf_counter() - partition_wall
        solved = minimize_ray(objective, lower=lower, upper=upper, x_tolerance=protocol["x_tolerance"], gap_tolerance=protocol["gap_tolerance"], max_iterations=protocol["max_iterations"])
        solve_report = asdict(solved)
        solve_report.update(owners=owners, setup_wall_seconds=setup_wall, wall_seconds=time.perf_counter() - partition_wall, cpu_seconds=time.process_time() - partition_cpu)
        solve_report["solver_message_numeric_bytes_estimate"] = int(owners * solved.evaluations * (6 * 8 + 2 * 8))
        partitions.append(solve_report)
        if reference is None:
            reference, alpha = objective, float(solved.alpha)
    require(all(item["numerical_converged"] for item in partitions), "one or more ray solves did not numerically converge")
    require(max(abs(item["alpha"] - alpha) for item in partitions) <= 1e-8, "partitioned alpha disagreement")
    require(max(abs(item["value"] - partitions[0]["value"]) for item in partitions) <= 1e-10, "partitioned objective disagreement")
    parent_eval = reference.evaluate(0.0)
    parent_error = abs(float(parent_eval.value) - float(training["parent_nll"].mean()))
    derivative_error = abs(float(parent_eval.derivative) - float(np.sum(gradient0 * direction)))
    require(parent_error <= 1e-10, "ray mean parent NLL mismatch")
    require(derivative_error <= 1e-10 * max(1.0, abs(float(parent_eval.derivative))), "ray parent gradient mismatch")
    q = quadratic_matrix(training, ridge, beta)
    arms = {}
    for name, scale in (("alpha0", 0.0), ("alpha1", 1.0), ("constrained", alpha)):
        delta = scale * direction
        value = objective_value(training, delta, ridge, beta)
        require(abs(value["regularized_ce"] - reference.evaluate(scale).value) <= 1e-10 * max(1.0, abs(value["regularized_ce"])), "direct/ray objective disagreement")
        gradient = objective_gradient(training, delta, ridge, beta)
        arms[name] = dict(value, alpha=scale, inside_numeric_preservation_interval=bool(lower <= scale <= upper),
                         unconstrained_writable_head_gap=asdict(constrained_matrix_gap(gradient, q, primal_value=value["regularized_ce"])),
                         panels={panel: panel_metrics(calibration[panel + "_hidden"], calibration[panel + "_logits"], delta, training["classes"]) for panel in ("adaptation", "protection")})
    delta = alpha * direction
    artifact = {"delta": delta, "classes": training["classes"].copy()}
    installation = {"performed": False, "reason": "parent F32 model rows not supplied", "model_installation_performed": False, "fresh_forward_performed": False}
    if parent_rows is not None:
        require(parent_rows.dtype == np.dtype("float32") and parent_rows.shape == direction.T.shape and bool(np.all(np.isfinite(parent_rows))), "parent rows must be finite F32 [classes,features]")
        rows = np.asarray(parent_rows.astype(np.float64) + delta.T, dtype=np.float32)
        require(bool(np.all(np.isfinite(rows))), "F32 candidate rows overflowed")
        effective = (rows.astype(np.float64) - parent_rows.astype(np.float64)).T.copy()
        value = objective_value(training, effective, ridge, beta)
        gradient = objective_gradient(training, effective, ridge, beta)
        installation = {"performed": True, "operation": "RN64(parent_F32 + ideal_delta_F64), then RN32 storage",
            "scope": "offline F32 parameter artifact and cached-feature diagnostics only",
            "model_installation_performed": False, "fresh_forward_performed": False,
            "maximum_parameter_rounding_error": float(np.max(np.abs(effective - delta))),
            "objective": value, "unconstrained_writable_head_gap": asdict(constrained_matrix_gap(gradient, q, primal_value=value["regularized_ce"])),
            "panels": {panel: panel_metrics(calibration[panel + "_hidden"], calibration[panel + "_logits"], effective, training["classes"]) for panel in ("adaptation", "protection")},
            "uniform_alpha_rounding_bound_claim": False, "complete_forward_guarantee": False}
        artifact.update(installed_delta=effective, installed_rows=rows)
    result.update(numerical_solve_completed=True, partitions=partitions, arms=arms,
                  parent_oracle=dict(parent_nll, ray_mean_nll_error=parent_error, parent_gradient_frobenius_error=gradient_error, directional_gradient_error=derivative_error),
                  installation_diagnostic=installation, wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu,
                  partition_execution="local sequential owner simulation; no network or parallel-speed claim")
    return result, artifact


def read_parent_rows(path, classes, vocabulary, features):
    path = regular_input(path)
    with path.open("rb") as stream:
        header_size_bytes = stream.read(8)
        require(len(header_size_bytes) == 8, "truncated safetensors header length")
        header_size = int.from_bytes(header_size_bytes, "little")
        require(0 < header_size <= 1024 * 1024, "invalid safetensors header size")
        raw = stream.read(header_size)
        require(len(raw) == header_size, "truncated safetensors header")
        header = json.loads(raw)
    tensor = header.get("embed_out.weight")
    storage_types = {"F16": ("<f2", 2), "F32": ("<f4", 4)}
    require(isinstance(tensor, dict) and tensor.get("dtype") in storage_types and tensor.get("shape") == [vocabulary, features], "unexpected parent head schema")
    storage_dtype, item_bytes = storage_types[tensor["dtype"]]
    offsets = tensor.get("data_offsets")
    require(isinstance(offsets, list) and len(offsets) == 2 and all(type(value) is int for value in offsets), "invalid tensor offsets")
    begin, end = offsets
    require(0 <= begin <= end and end - begin == vocabulary * features * item_bytes and 8 + header_size + end <= path.stat().st_size, "parent head offsets outside file")
    matrix = np.memmap(path, dtype=storage_dtype, mode="r", offset=8 + header_size + begin, shape=(vocabulary, features))
    # Original runtime constructs an F32 model before load_state_dict. Every
    # finite F16 value lifts exactly to F32, including subnormals and signed zero.
    rows = np.asarray(matrix[np.asarray(classes)], dtype=np.float32).copy()
    require(bool(np.all(np.isfinite(rows))), "nonfinite parent head rows")
    return rows


def source_paths():
    return {"run_cache_ray.py": HERE / "run_cache_ray.py", "PROTOCOL.json": HERE / "PROTOCOL.json",
            "ce_ray.py": HERE.parent / "ce_ray" / "ce_ray.py", "curvature_gap.py": HERE.parent / "ce_ray" / "curvature_gap.py",
            "preservation_interval.py": HERE.parent / "field_spd" / "preservation_interval.py"}


def execute(args):
    wall, cpu = time.perf_counter(), time.process_time()
    output = Path(args.out)
    require(output.is_absolute(), "output path must be absolute")
    output.mkdir(parents=True, exist_ok=False)
    try:
        protocol = json.loads((HERE / "PROTOCOL.json").read_text(encoding="utf-8"))
        sources = {name: sha(path) for name, path in source_paths().items()}
        inputs = {"training": Path(args.training_cache), "calibration": Path(args.calibration_cache), "direction": Path(args.direction)}
        if args.parent_model is not None:
            inputs["parent_model"] = Path(args.parent_model)
        write_json(output / "STARTED.json", {"protocol_id": protocol["id"], "source_sha256": sources,
                   "input_paths": {key: str(path) for key, path in inputs.items()}, "fresh_holdout_claim": False})
        identities = {}
        for name, path in inputs.items():
            regular_input(path)
            identities[name] = {"sha256": sha(path), "file_bytes": path.stat().st_size}
            pin = protocol["inputs"][name]
            require(identities[name]["sha256"] == pin["sha256"], name + " SHA256 mismatch")
            if "file_bytes" in pin:
                require(identities[name]["file_bytes"] == pin["file_bytes"], name + " byte count mismatch")
        arrays = {}
        for name in ("training", "calibration", "direction"):
            with np.load(inputs[name], allow_pickle=False) as archive:
                arrays[name] = {key: archive[key].copy() for key in archive.files}
        loaded_array_bytes = sum(value.nbytes for group in arrays.values() for value in group.values())
        training, calibration, selected = arrays["training"], arrays["calibration"], arrays["direction"]
        validated_arrays(training, calibration, selected, protocol["dimensions"])
        parent_rows = None
        if "parent_model" in inputs:
            parent_rows = read_parent_rows(inputs["parent_model"], training["classes"], protocol["dimensions"]["vocabulary"], protocol["dimensions"]["features"])
        direct, construction = direct_proposal(training, calibration, selected, protocol)
        proposals = {}
        for name, candidate in (("N_rho1e-06_beta16", selected), ("Q_parent_gradient", direct)):
            report, artifact = analyze(training, calibration, candidate, protocol, parent_rows)
            if artifact is not None:
                path = output / (name + "_RAY_CANDIDATE.npz")
                np.savez_compressed(path, **artifact)
                with np.load(path, allow_pickle=False) as saved:
                    require(set(saved.files) == set(artifact), "saved candidate keys mismatch")
                    for key, expected in artifact.items():
                        actual = saved[key]
                        require(actual.shape == expected.shape and actual.dtype == expected.dtype and actual.tobytes() == expected.tobytes(), "candidate readback mismatch: " + key)
                report["candidate_artifact"] = {"filename": path.name, "sha256": sha(path), "file_bytes": path.stat().st_size, "exact_npz_readback_verified": True}
            proposals[name] = report
        for name, path in inputs.items():
            require(sha(regular_input(path)) == identities[name]["sha256"], "input changed during execution: " + name)
        require(sources == {name: sha(path) for name, path in source_paths().items()}, "source changed during execution")
        result = {"protocol_id": protocol["id"], "complete": True, "source_sha256": sources, "input_identities": identities,
                  "proposals": proposals, "direct_proposal_construction": construction, "winner_selected": False,
                  "environment": {"python": sys.version, "numpy": np.__version__, "platform": platform.platform(), "logical_cpu_count": os.cpu_count(),
                      "thread_environment": {key: os.environ.get(key) for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")}},
                  "cost": {"wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu,
                      "input_file_bytes": sum(item["file_bytes"] for item in identities.values()), "loaded_numpy_array_bytes": loaded_array_bytes,
                      "scope": "includes hash/schema checks, both proposals, repeated partition solves, full-vocabulary panels and artifact readback; excludes old Newton direction training and original cache acquisition",
                      "network_bytes_measured": False, "distributed_speedup_claim": False},
                  "fresh_holdout_claim": False, "final_data_loaded": False, "model_forward_performed": False, "deployment_claim": False}
        write_json(output / "RESULT.json", result)
        return result
    except Exception as error:
        write_json(output / "FAILED.json", {"complete": False, "error_type": type(error).__name__, "error": str(error), "traceback": traceback.format_exc(),
                   "wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu})
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--training-cache", required=True)
    parser.add_argument("--calibration-cache", required=True)
    parser.add_argument("--direction", required=True)
    parser.add_argument("--parent-model")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    result = execute(args)
    print(json.dumps({"protocol_id": result["protocol_id"], "complete": result["complete"], "out": args.out}, sort_keys=True))


if __name__ == "__main__":
    main()



