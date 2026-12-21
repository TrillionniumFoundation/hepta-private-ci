"""Paired noisy-event inverse, forward sensitivity and reverse BP workflows."""

import time

IMPORT_STARTED = time.perf_counter()

import argparse
import copy
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

import numpy as np
import scipy
from scipy.optimize import minimize


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PROTOCOL = json.loads((HERE / "PROTOCOL.json").read_text())


def json_value(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {key: json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_value(item) for item in value]
    return value


def save_json(path, value):
    with path.open("x") as stream:
        json.dump(json_value(value), stream, indent=2, allow_nan=False)
        stream.write("\n")


def load_sources(commit):
    if len(commit) != 40 or any(character not in "0123456789abcdef" for character in commit):
        raise ValueError("An exact 40-character source commit is required")
    for directory in (HERE.parent / "qvi_dynamic_v1", HERE.parent / "qvi_dynamic_event_id_v1",
                      HERE.parent / "qvi_dynamic_forward_fit_v1", HERE):
        sys.path.insert(0, str(directory))
    training = importlib.import_module("run_training")
    identifier = importlib.import_module("event_identifier")
    geometry = importlib.import_module("noise_geometry")
    forward_solver = importlib.import_module("forward_fit")
    paths = [ROOT / relative for relative in training.SOURCE_PATHS]
    paths += [HERE / name for name in ("run_noise_stress.py", "PROTOCOL.json", "noise_geometry.py")]
    paths += [Path(identifier.__file__), Path(forward_solver.__file__)]
    manifest = []
    for path in paths:
        relative = str(path.relative_to(ROOT))
        expected = subprocess.check_output(["git", "show", f"{commit}:{relative}"], cwd=ROOT)
        actual = path.read_bytes()
        if actual != expected:
            raise ValueError("Local source differs from pinned commit: " + relative)
        manifest.append({"path": relative, "bytes": len(actual), "sha256": hashlib.sha256(actual).hexdigest()})
    return training, identifier, geometry, forward_solver, manifest


def fit_bp(training, template, data, protocol):
    counts = training.counters()
    initial = np.asarray(protocol["initial_parameters"][0])
    try:
        checked = training.objective(template, initial, data, counts, True)
        differences = np.zeros(5)
        for index in range(5):
            shift = np.zeros(5)
            shift[index] = protocol["gradient_difference_step"]
            upper = training.objective(template, initial + shift, data, counts)["loss"]
            lower = training.objective(template, initial - shift, data, counts)["loss"]
            differences[index] = (upper - lower) / (2 * shift[index])
        gradient_error = float(np.max(np.abs(checked["gradient"] - differences)))
    except (ValueError, ArithmeticError, np.linalg.LinAlgError) as error:
        return {"status": "rejected", "code": "gradient_check_failed", "error_type": type(error).__name__,
                "message": str(error), "counts": counts, "partial_trace": getattr(error, "partial_trace", None),
                "counts_scope": "returned calls only; failed-call internal work unknown"}
    if not np.isfinite(gradient_error) or gradient_error > protocol["gradient_absolute_tolerance"]:
        return {"status": "rejected", "code": "gradient_check", "gradient_max_error": gradient_error,
                "analytic_gradient": checked["gradient"], "finite_difference": differences, "counts": counts}
    attempts = []
    for start in protocol["initial_parameters"]:
        history = []

        def objective(values):
            result = training.objective(template, values, data, counts, True)
            history.append({"parameters": values.copy(), "loss": result["loss"]})
            return result["loss"], result["gradient"]

        options = dict(protocol["optimizer"])
        method = options.pop("method")
        try:
            optimized = minimize(objective, start, jac=True, method=method,
                                 bounds=protocol["bounds"], options=options)
            final = training.objective(template, optimized.x, data, counts)
            if not np.isfinite(optimized.x).all() or not np.isfinite(final["loss"]):
                raise ValueError("Nonfinite BP candidate or final training loss")
            attempts.append({"status": "candidate", "parameters": optimized.x, "train_loss": final["loss"],
                             "optimizer_success": bool(optimized.success), "message": str(optimized.message),
                             "iterations": int(optimized.nit), "evaluations": int(optimized.nfev), "history": history})
        except (ValueError, ArithmeticError, np.linalg.LinAlgError) as error:
            attempts.append({"status": "rejected", "error_type": type(error).__name__, "message": str(error),
                             "history": history, "partial_trace": getattr(error, "partial_trace", None),
                             "counts_scope": "returned calls only; failed-call internal work unknown"})
    available = [index for index, attempt in enumerate(attempts) if attempt["status"] == "candidate"]
    if not available:
        return {"status": "rejected", "code": "all_bp_attempts_failed", "attempts": attempts, "counts": counts}
    selected = min(available, key=lambda index: attempts[index]["train_loss"])
    return {"status": "candidate", "parameters": attempts[selected]["parameters"], "attempts": attempts,
            "selected_attempt": selected, "gradient_max_error": gradient_error,
            "analytic_gradient": checked["gradient"], "finite_difference": differences, "counts": counts}


def fit_direct(identifier, geometry, template, data, method, noise_std, protocol):
    known = identifier.mask_unknowns(template)
    if method == "pair_gls" and noise_std > 0:
        return geometry.pairwise_prefix_candidates(known, data, protocol["bounds"], noise_std)
    result = identifier.identify(known, data, parameter_bounds=protocol["bounds"])
    result["covariance"] = geometry.propagated_covariance(result["observation_jacobian"], noise_std ** 2)
    result["zero_noise_route"] = method == "pair_gls" and noise_std == 0
    return result


def fit_method(training, identifier, geometry, forward_solver, template, data, method, noise_std, protocol):
    if method == "bp":
        return fit_bp(training, template, data, protocol)
    if method in ("prefix", "pair_gls"):
        return fit_direct(identifier, geometry, template, data, method, noise_std, protocol)
    if method not in ("prefix_forward", "fixed_forward"):
        raise ValueError("Unknown fitting method: " + method)
    initialization = None
    starts = protocol["initial_parameters"]
    if method == "prefix_forward":
        initialization = fit_direct(identifier, geometry, template, data, "prefix", noise_std, protocol)
        if initialization.get("status") != "candidate":
            return {"status": "rejected", "code": "prefix_initialization_rejected",
                    "initialization": initialization, "counts": {"prefix": initialization.get("counts")}}
        starts = [initialization["parameters"]]
    result = forward_solver.fit_forward(training, template, data, starts, protocol["bounds"], protocol["forward_optimizer"])
    result["initialization_kind"] = "pooled_prefix" if initialization is not None else "two_fixed_starts"
    if initialization is not None:
        result["counts"] = {"prefix": initialization.get("counts"), "forward": result["counts"]}
        result["initialization"] = initialization
    return result


def evaluate(training, template, parameters, data, noise_std, protocol):
    counts = training.counters()
    try:
        result = training.objective(template, parameters, data, counts)
    except (ValueError, ArithmeticError, np.linalg.LinAlgError) as error:
        error.replay_counts = counts
        raise
    target = np.stack([item["target"] for item in data])
    rmse = float(np.sqrt(np.mean((result["predictions"] - target) ** 2)))
    mass_error = float(np.max(np.abs(result["mass"] - 1.)))
    ceiling = max(protocol["holdout_rmse_floor"], protocol["holdout_rmse_noise_multiplier"] * noise_std)
    return {"rmse": rmse, "mass_error": mass_error, "rmse_ceiling": ceiling,
            "endpoint_pass": bool(rmse <= ceiling and mass_error <= protocol["mass_tolerance"]),
            "counts": counts}, result["predictions"]


def run_case(training, identifier, geometry, forward_solver, seed, level_index, directory, startup_seconds):
    shared_started = time.perf_counter()
    template = training.configuration()
    teacher = training.with_parameters(template, PROTOCOL["teacher_parameters"])
    generator = np.random.default_rng(seed)
    common_counts = {}
    try:
        clean, train_counts = training.observations(teacher, generator, PROTOCOL["train_trajectories"], PROTOCOL["train_steps"])
        common_counts["train_generation"] = train_counts
        heldout, heldout_counts = training.observations(teacher, generator, PROTOCOL["heldout_trajectories"], PROTOCOL["heldout_steps"], True)
        common_counts["heldout_generation"] = heldout_counts
    except (ValueError, ArithmeticError, np.linalg.LinAlgError) as error:
        elapsed = time.perf_counter() - shared_started + startup_seconds
        report = {"seed": seed, "noise_std": PROTOCOL["noise_standard_deviations"][level_index],
                  "status": "generation_failed", "error_type": type(error).__name__, "message": str(error),
                  "partial_trace": getattr(error, "partial_trace", None), "common_counts": common_counts,
                  "failed_call_counts": "unknown except returned partial trace", "common_seconds_per_arm": elapsed,
                  "methods": {name: {"status": "not_run", "endpoint_pass": False,
                              "exclusive_seconds": 0., "inclusive_seconds": elapsed} for name in PROTOCOL["methods"]}}
        save_json(directory / "result.json", report)
        print(json.dumps({"seed": seed, "level": level_index, "status": "generation_failed", "message": str(error)}), flush=True)
        return report
    data = training.learner_data(clean)
    heldout = training.learner_data(heldout)
    noise_std = PROTOCOL["noise_standard_deviations"][level_index]
    arrays = {}
    for split, records in (("clean_train", data), ("heldout", heldout)):
        for key in ("u", "x0", "b0", "target"):
            arrays[split + "_" + key] = np.stack([item[key] for item in records])
    normalized_noise = generator.normal(size=arrays["clean_train_target"].shape)
    for index, item in enumerate(data):
        item["target"] = item["target"].copy() + noise_std * normalized_noise[index]
    arrays["normalized_noise"] = normalized_noise
    arrays["noisy_train_target"] = np.stack([item["target"] for item in data])
    np.savez_compressed(directory / "observations.npz", **arrays)
    common_seconds = time.perf_counter() - shared_started + startup_seconds
    report = {"seed": seed, "noise_std": noise_std, "common_seconds_per_arm": common_seconds,
              "common_counts": common_counts,
              "learner_keys": list(data[0]), "available_training_labels": int(arrays["noisy_train_target"].size),
              "prefix_used_labels": 4 * len(data), "methods": {}}
    methods = PROTOCOL["methods"]
    offset = (seed + level_index) % len(methods)
    for method in methods[offset:] + methods[:offset]:
        started = time.perf_counter()
        candidate, train_validation = None, None
        try:
            candidate = fit_method(training, identifier, geometry, forward_solver, template,
                                   copy.deepcopy(data), method, noise_std, PROTOCOL)
            save_json(directory / (method + "_before_heldout.json"), candidate)
            if candidate.get("status") != "candidate":
                report["methods"][method] = {"status": "rejected", "evidence": candidate, "endpoint_pass": False}
            else:
                train_validation, _train_predictions = evaluate(training, template, candidate["parameters"], data, noise_std, PROTOCOL)
                validation, predictions = evaluate(training, template, candidate["parameters"], heldout, noise_std, PROTOCOL)
                validation["training_replay"] = {key: train_validation[key] for key in ("rmse", "mass_error", "counts")}
                delta = np.asarray(candidate["parameters"]) - PROTOCOL["teacher_parameters"]
                validation["parameter_max_error"] = float(np.max(np.abs(delta)))
                covariance = candidate.get("covariance")
                if covariance is not None and noise_std > 0:
                    try:
                        diagnostic = float(delta @ np.linalg.solve(covariance, delta))
                        if not np.isfinite(diagnostic) or diagnostic < 0:
                            raise ValueError("Nonfinite or negative covariance diagnostic")
                        validation["linearized_mahalanobis_squared"] = diagnostic
                    except (ValueError, ArithmeticError, np.linalg.LinAlgError) as error:
                        validation["covariance_diagnostic_unavailable"] = str(error)
                np.savez_compressed(directory / (method + "_predictions.npz"), predictions=predictions)
                report["methods"][method] = {"status": "candidate", "parameters": candidate["parameters"],
                                              "fit_counts": candidate.get("counts"), **validation}
        except (ValueError, ArithmeticError, np.linalg.LinAlgError) as error:
            report["methods"][method] = {"status": "rejected", "error_type": type(error).__name__,
                "message": str(error), "code": getattr(error, "code", None),
                "partial_evidence": getattr(error, "evidence", None), "endpoint_pass": False,
                "fit_counts": candidate.get("counts") if candidate is not None else None,
                "completed_training_replay": train_validation,
                "failed_replay_counts": getattr(error, "replay_counts", None),
                "partial_trace": getattr(error, "partial_trace", None),
                "failed_call_counts": "unavailable unless present in partial_evidence; wall time retained"}
        result = report["methods"][method]
        result["exclusive_seconds"] = time.perf_counter() - started
        result["inclusive_seconds"] = result["exclusive_seconds"] + common_seconds
        progress = {key: result.get(key) for key in ("status", "endpoint_pass", "rmse", "parameter_max_error", "inclusive_seconds", "message")}
        print(json.dumps(json_value({"seed": seed, "noise": noise_std, "method": method, "result": progress})), flush=True)
    save_json(directory / "result.json", report)
    return report


def summary(cases):
    rows = []
    for noise_std in PROTOCOL["noise_standard_deviations"]:
        selected = [case for case in cases if case["noise_std"] == noise_std]
        for method in PROTOCOL["methods"]:
            results = [case["methods"][method] for case in selected]
            passed = sum(result["endpoint_pass"] for result in results)
            matched = bool(selected) and passed == len(selected) and all(case["methods"]["bp"]["endpoint_pass"] for case in selected)
            row = {"noise_std": noise_std, "method": method, "cases": len(selected), "endpoint_passes": passed,
                   "inclusive_seconds": sum(result["inclusive_seconds"] for result in results),
                   "rmse": [result.get("rmse") for result in results],
                   "parameter_max_error": [result.get("parameter_max_error") for result in results],
                   "matched_quality_time_ratio": None}
            if matched and method != "bp":
                row["matched_quality_time_ratio"] = sum(case["methods"]["bp"]["inclusive_seconds"] for case in selected) / row["inclusive_seconds"]
            rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--development", action="store_true")
    arguments = parser.parse_args()
    arguments.output.mkdir(parents=True, exist_ok=False)
    training, identifier, geometry, forward_solver, manifest = load_sources(arguments.source_commit)
    receipt = {"source_commit": arguments.source_commit, "source_manifest": manifest, "protocol": PROTOCOL,
               "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
               "platform": platform.platform(), "processor": platform.processor(), "mode": "development" if arguments.development else "qualification",
               "thread_environment": {key: os.environ.get(key) for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS")},
               "hardware_isolation": "not reserved; paired sequential local CPU workflows", "unknown_costs": ["agent design", "API tokens", "energy", "upstream model training"]}
    save_json(arguments.output / "receipt.json", receipt)
    startup_seconds = time.perf_counter() - IMPORT_STARTED
    cases = []
    seeds = PROTOCOL["development_seeds" if arguments.development else "qualification_seeds"]
    for seed in seeds:
        for level_index in range(len(PROTOCOL["noise_standard_deviations"])):
            directory = arguments.output / f"seed{seed}_level{level_index}"
            directory.mkdir()
            cases.append(run_case(training, identifier, geometry, forward_solver, seed, level_index, directory, startup_seconds))
    save_json(arguments.output / "summary.json", {"rows": summary(cases), "wall_seconds": time.perf_counter() - IMPORT_STARTED})


if __name__ == "__main__":
    main()
