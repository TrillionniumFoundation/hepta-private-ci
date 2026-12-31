"""Matched historical frozen-readout cost control; no body training or new data."""
import time

START_WALL = time.perf_counter()
START_CPU = time.process_time()

import argparse
import hashlib
import importlib.metadata
import importlib.util
import io
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import traceback
import zipfile


HERE = Path(__file__).resolve().parent
THREAD_KEYS = ["OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
               "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def clocks():
    return time.perf_counter(), time.process_time()


def elapsed(start):
    return {"wall_seconds": time.perf_counter() - start[0],
            "cpu_seconds": time.process_time() - start[1]}


def memory():
    rss = None
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith("VmRSS:"):
            rss = int(line.split()[1]) * 1024
            break
    return {"rss_bytes": rss,
            "process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024}


def load_reference(directory, protocol):
    script = (directory / "run.py").read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(script)).encode() + b"\0" + script).hexdigest()
    if blob != protocol["reference_script_git_blob"]:
        raise ValueError("reference source identity mismatch")
    raw = (directory / "PROTOCOL.json").read_bytes()
    if digest(raw) != protocol["reference_protocol_sha256"]:
        raise ValueError("reference protocol identity mismatch")
    spec = importlib.util.spec_from_file_location("frozen_readout_reference", directory / "run.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, json.loads(raw)


def load_fit(np, ref, original, archive_path):
    raw = archive_path.read_bytes()
    ref.require(digest(raw) == original["archive_sha256"], "archive identity mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        blobs = {role: archive.read(name) for role, name in original["members"].items()}
    for role, expected in original["pinned_input_sha256"].items():
        ref.require(digest(blobs[role]) == expected, "pinned input identity mismatch")
    initial = blobs["initializer"]
    ref.require(initial == blobs["pinned_initializer"] and len(initial) == 166 * 8,
                "initializer identity/shape mismatch")
    prior = np.frombuffer(initial, dtype="<f8")[76:].reshape(9, 10).copy()
    x, labels, saved = ref.read_features(
        blobs["fit_features"], ref.fixture_labels(blobs["fit_input"], 5999),
        [(37 * i + 17) % 1000 for i in range(256)])
    target = np.eye(10, dtype=np.float64)[labels]
    ref.require(x.dtype == target.dtype == prior.dtype == np.dtype("float64"), "dtype mismatch")
    ref.finite(x, target, prior)
    return x, labels, target, prior, saved, blobs


def optimize_autodiff(np, ref, anp, grad, optimizers, method, x, target, prior, ridge, protocol):
    setup_start = clocks()
    gram = x.T @ x + ridge * np.eye(x.shape[1])
    rhs = x.T @ target + ridge * prior
    scale = 1 + float(np.max(np.abs(rhs)))
    spectrum = np.linalg.eigvalsh(gram) if method == "sgd" else None
    rate = 1 / (2 * float(spectrum[-1])) if method == "sgd" else 0.01

    def objective(weights):
        return anp.sum((anp.dot(x, weights) - target)**2) + ridge * anp.sum((weights - prior)**2)

    differentiate = grad(objective)
    calls = 0

    def actual_gradient(weights, iteration):
        nonlocal calls
        calls += 1
        result = differentiate(weights)
        ref.finite(weights, result)
        return result

    errors = []
    for point in [prior, prior + np.linspace(-0.1, 0.1, prior.size).reshape(prior.shape)]:
        automatic = actual_gradient(point, -1)
        exact = 2 * (gram @ point - rhs)
        error = float(np.max(np.abs(automatic - exact)) / (1 + np.max(np.abs(exact))))
        ref.require(error <= 1e-12, "reverse-mode gradient control failed")
        errors.append(error)
    setup_timing = elapsed(setup_start)
    budget = protocol["optimization_budget"]
    maximum = budget["max_updates"]
    tolerance = budget["normal_equation_scaled_residual_tolerance"]
    trace_indices = set(budget["trace_updates"])
    trace, diagnostic_calls = [], 0
    primal_trace_evaluations = 0

    class ReachedTolerance(Exception):
        def __init__(self, weights, updates):
            self.weights = weights.copy()
            self.updates = updates

    def callback(weights, updates, gradient):
        nonlocal diagnostic_calls, primal_trace_evaluations
        if updates % budget["check_every_updates"] != 0:
            return
        diagnostic_calls += 1
        residual = float(np.max(np.abs(gradient)) / (2 * scale))
        if updates in trace_indices or residual <= tolerance:
            primal_trace_evaluations += 1
            trace.append({"completed_updates": updates, "objective": float(objective(weights)),
                          "normal_equation_scaled_residual": residual})
        if residual <= tolerance:
            raise ReachedTolerance(weights, updates)

    loop_start = clocks()
    converged_at_callback = False
    try:
        if method == "sgd":
            weights = optimizers.sgd(actual_gradient, prior.copy(), callback=callback,
                                     num_iters=maximum, step_size=rate, mass=0.0)
        else:
            weights = optimizers.adam(actual_gradient, prior.copy(), callback=callback,
                                      num_iters=maximum, step_size=rate,
                                      b1=0.9, b2=0.999, eps=1e-8)
        updates = maximum
    except ReachedTolerance as done:
        weights, updates = done.weights, done.updates
        converged_at_callback = True
    loop_timing = elapsed(loop_start)
    # The library callback observes weights before an update. This final call
    # explicitly measures the returned post-budget or stopped parameters.
    final_gradient = actual_gradient(weights, updates)
    residual = float(np.max(np.abs(final_gradient)) / (2 * scale))
    primal_trace_evaluations += 1
    trace.append({"completed_updates": updates, "objective": float(objective(weights)),
                  "normal_equation_scaled_residual": residual, "returned_parameters": True})
    return weights, {
        "engine": "HIPS Autograd reverse mode + package optimizer",
        "full_batch": True, "learning_rate": rate,
        "completed_updates": updates, "actual_reverse_mode_gradient_calls": calls,
        "gradient_control_calls": 2, "post_training_gradient_calls": 1,
        "in_loop_diagnostic_checks": diagnostic_calls,
        "extra_primal_trace_evaluations": primal_trace_evaluations,
        "converged_at_callback": converged_at_callback,
        "converged": residual <= tolerance,
        "budget_exhausted": updates == maximum and residual > tolerance,
        "gradient_control_relative_errors": errors,
        "setup_and_gradient_controls_timing": setup_timing,
        "optimizer_loop_including_diagnostics_timing": loop_timing,
        "trace": trace,
    }


def worker(args, protocol, protocol_bytes):
    args.out.mkdir(parents=True, exist_ok=False)
    imports_start = clocks()
    import numpy as np
    ref, original = load_reference(args.reference_dir, protocol)
    anp = grad = optimizers = None
    if args.worker in ("sgd", "adam"):
        import autograd.numpy as anp
        from autograd import grad
        from autograd.misc import optimizers
        ref.require(importlib.metadata.version("autograd") == "1.8.0", "autograd version mismatch")
    import_timing = elapsed(imports_start)
    after_imports = memory()
    input_start = clocks()
    x, labels, target, prior, saved, blobs = load_fit(np, ref, original, args.archive)
    ridge = original["objective"]["lambda"]
    ref.require(ridge == protocol["objective"]["lambda"] == 1.0, "ridge mismatch")
    input_timing = elapsed(input_start)
    before_update = memory()
    update_start = clocks()
    if args.worker == "batch":
        weights, original_timing, rank, singular = ref.timed_batch(x, target, prior, ridge)
        method = {"engine": "unchanged reference NumPy lstsq", "batch_solves": 1,
                  "rank": rank, "singular_values": singular.tolist(), "converged": True,
                  "original_method_only_timing": original_timing}
    elif args.worker == "rls":
        weights, covariance, original_timing, denominator = ref.timed_stream(x, target, prior, ridge)
        method = {"engine": "unchanged reference RLS", "stream_updates": len(x),
                  "minimum_denominator": denominator, "converged": True,
                  "covariance_bytes": covariance.nbytes,
                  "original_method_only_timing": original_timing}
    else:
        weights, method = optimize_autodiff(np, ref, anp, grad, optimizers, args.worker,
                                           x, target, prior, ridge, protocol)
    ref.finite(weights)
    ref.require(weights.dtype == np.dtype("float64"), "returned dtype mismatch")
    update_timing = elapsed(update_start)
    after_update = memory()
    verification_start = clocks()
    optimum = weights if args.worker == "batch" else ref.timed_batch(x, target, prior, ridge)[0]
    gram = x.T @ x + ridge * np.eye(x.shape[1])
    rhs = x.T @ target + ridge * prior
    measured, _, _, _ = ref.metrics(x, labels, weights, prior, ridge)
    best, _, _, _ = ref.metrics(x, labels, optimum, prior, ridge)
    delta = weights - optimum
    stable_gap = float(np.sum(delta * (gram @ delta)))
    signed_gap = measured["regularized_squared_objective"] - best["regularized_squared_objective"]
    residual = float(np.max(np.abs(gram @ weights - rhs)) / (1 + np.max(np.abs(rhs))))
    if args.worker in ("batch", "rls"):
        ref.require(residual <= original["required_validation"]["normal_equation_scaled_residual_tolerance"],
                    "analytical solver stationarity failed")
    controls = {"reference_optimum_objective": best["regularized_squared_objective"],
                "signed_objective_gap": signed_gap, "stable_quadratic_gap": stable_gap,
                "objective_gap_identity_residual": signed_gap - stable_gap,
                "normal_equation_scaled_residual": residual,
                "max_absolute_parameter_error_to_optimum": float(np.max(np.abs(delta))),
                "gram_condition_number": float(np.linalg.cond(gram)),
                "prior_penalty": measured["prior_penalty"]}
    verification_timing = elapsed(verification_start)
    evaluation_start = clocks()
    # Historical development data is interpreted only after fitting and stopping.
    development, development_labels, dev_saved = ref.read_features(
        blobs["development_features"], ref.fixture_labels(blobs["development_input"], 1495),
        list(range(1495)))
    evaluation = {"fit": measured}
    for name, matrix, target_labels in [
            ("old_fit_prefix_128", x[:128], labels[:128]),
            ("new_fit_suffix_128", x[128:], labels[128:]),
            ("historical_development", development, development_labels)]:
        evaluation[name] = ref.metrics(matrix, target_labels, weights, prior, ridge)[0]
    baseline = {}
    for name, matrix, target_labels, retained in [
            ("fit", x, labels, saved),
            ("historical_development", development, development_labels, dev_saved)]:
        baseline[name], logits, _, predictions = ref.metrics(matrix, target_labels, prior, prior, ridge)
        error = float(np.max(np.abs(logits - retained["logits"])))
        ref.require(error <= original["required_validation"]["saved_baseline_logit_absolute_tolerance"],
                    "retained baseline logits disagree")
        ref.require(np.array_equal(predictions, retained["predictions"]), "retained predictions disagree")
    evaluation_timing = elapsed(evaluation_start)
    artifact_start = clocks()
    np.savez(args.out / "WEIGHTS.npz", weights=weights, original_prior=prior)
    artifact_timing = elapsed(artifact_start)
    receipt = {
        "schema": "hepta.research.frozen-readout-autodiff-cost.result.v1",
        "completed": True, "method": args.worker, "repetition": args.repetition,
        "protocol_sha256": digest(protocol_bytes), "script_sha256": digest(Path(__file__).read_bytes()),
        "reference_commit": protocol["reference_commit"],
        "archive_sha256": original["archive_sha256"],
        "fit_row_ids": saved["ids"],
        "environment": {"python": platform.python_version(), "numpy": np.__version__,
                        "autograd": importlib.metadata.version("autograd"),
                        "platform": platform.platform(), "thread_settings": {k: os.environ.get(k) for k in THREAD_KEYS},
                        "load_average": list(os.getloadavg())},
        "objective": protocol["objective"], "method_measurements": method,
        "quality": controls, "evaluation": evaluation, "baseline": baseline,
        "timing": {"imports": import_timing, "archive_io_hash_decode": input_timing,
                   "all_update": update_timing, "reference_and_final_validation": verification_timing,
                   "fit_development_evaluation_and_baseline_validation": evaluation_timing,
                   "weights_artifact_write": artifact_timing,
                   "worker_through_receipt_construction": elapsed((START_WALL, START_CPU))},
        "memory": {"after_imports": after_imports, "before_update": before_update,
                   "after_update": after_update, "through_final_evaluation": memory(),
                   "known_fit_arrays_bytes": int(x.nbytes + target.nbytes + prior.nbytes),
                   "weight_bytes": weights.nbytes,
                   "scope": protocol["measurement"]["memory"]},
        "body_forward_calls": 0, "body_reverse_mode_calls": 0,
        "development_updates": 0, "hyperparameter_searches": 0,
        "not_claimed": protocol["not_claimed"],
    }
    (args.out / "RESULT.json").write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"method": args.worker, "repetition": args.repetition,
                      "converged": method["converged"], "quality": controls,
                      "all_update": update_timing, "peak_rss_bytes": memory()["process_peak_rss_bytes"]}))


def orchestrate(args, protocol, protocol_bytes):
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "COST_PROTOCOL.json").write_bytes(protocol_bytes)
    env = dict(os.environ, **{key: "1" for key in THREAD_KEYS})
    receipts = []
    for repetition, order in enumerate(protocol["measurement"]["orders"]):
        for method in order:
            name = f"{repetition:02d}_{method}"
            child_out = args.out / name
            command = [sys.executable, str(Path(__file__).resolve()),
                       "--worker", method, "--repetition", str(repetition),
                       "--reference-dir", str(args.reference_dir), "--archive", str(args.archive),
                       "--protocol", str(args.protocol), "--out", str(child_out)]
            start = time.perf_counter()
            with (args.out / (name + ".log")).open("w") as log:
                result = subprocess.run(command, env=env, stdout=log, stderr=subprocess.STDOUT)
            receipt = {"method": method, "repetition": repetition, "argv": command,
                       "returncode": result.returncode,
                       "complete_process_wall_seconds": time.perf_counter() - start,
                       "log": name + ".log", "output_directory": name}
            path = child_out / "RESULT.json"
            if path.exists():
                receipt["result"] = json.loads(path.read_text())
            receipts.append(receipt)
            (args.out / "ALL_RESULTS.json").write_text(json.dumps({
                "schema": "hepta.research.frozen-readout-autodiff-cost.collection.v1",
                "protocol_sha256": digest(protocol_bytes), "runs": receipts}, indent=2, allow_nan=False) + "\n")
            print(json.dumps({key: value for key, value in receipt.items() if key != "result"}), flush=True)
    return int(any(row["returncode"] for row in receipts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-dir", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, default=HERE / "COST_PROTOCOL.json")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--worker", choices=["batch", "rls", "sgd", "adam"])
    parser.add_argument("--repetition", type=int, default=0)
    args = parser.parse_args()
    protocol_bytes = args.protocol.read_bytes()
    protocol = json.loads(protocol_bytes)
    if args.worker:
        try:
            worker(args, protocol, protocol_bytes)
        except Exception:
            args.out.mkdir(parents=True, exist_ok=True)
            (args.out / "FAILURE.json").write_text(json.dumps({
                "method": args.worker, "repetition": args.repetition,
                "completed": False, "error": traceback.format_exc(),
                "protocol_sha256": digest(protocol_bytes)}, indent=2) + "\n")
            raise
        return 0
    return orchestrate(args, protocol, protocol_bytes)


if __name__ == "__main__":
    raise SystemExit(main())
