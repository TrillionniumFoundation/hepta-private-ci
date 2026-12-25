"""Read-only post-seal CE stopping diagnostics. No model, optimizer step, calibration or test."""
import argparse
import hashlib
import importlib
import inspect
import json
import math
import pathlib
import sys
import time
import numpy as np

FREEZE_SHA256 = "ce7543fa51df8ec93caa5b76aaedd9d88370eae8eec3d71e5aed8e1b7aad1c91"

def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()

def run(args):
    started = time.perf_counter()
    selection_path = pathlib.Path(args.selection).resolve()
    root = selection_path.parent
    worker = pathlib.Path(args.worker_source).resolve()
    if sha(selection_path) != args.selection_sha256:
        raise ValueError("sealed selection SHA mismatch")
    if sha(args.source_freeze) != FREEZE_SHA256:
        raise ValueError("v5 runnable freeze mismatch")
    selected = json.loads(selection_path.read_text())
    frozen = json.loads(pathlib.Path(args.source_freeze).read_text())
    for name, pin in frozen["files"].items():
        if sha(worker / name) != pin["sha256"]:
            raise ValueError("frozen worker source mismatch: " + name)
    sys.path.insert(0, str(worker))
    from natural_runtime import verify_sources, set_threads
    from natural_objectives import statistics, CrossEntropy
    set_threads()
    if verify_sources(args.source_freeze) != selected["sources"]:
        raise ValueError("selection environment differs from frozen environment")
    import torch
    observations = root / "TRAINING_OBSERVATIONS.npz"
    if sha(observations) != selected["training_observations_sha256"]:
        raise ValueError("training observations SHA mismatch")
    pins = {str(selection_path): sha(selection_path),
            str(pathlib.Path(args.source_freeze).resolve()): sha(args.source_freeze),
            str(observations): sha(observations)}
    with np.load(observations, allow_pickle=False) as data:
        h = data["hidden"].copy()
        p = data["protected_hidden"].copy()
        z = data["class_logits"].copy()
        rest = data["rest_logsumexp"].copy()
        labels = data["labels"].copy()
        maximum = data["maximum_logits"].copy()
        own = data["own_logits"].copy()
        classes = data["classes"].copy()
    stats = statistics(h, p, labels, maximum, own)
    if not np.array_equal(classes, stats["classes"]):
        raise ValueError("class union differs")
    ce = CrossEntropy(stats, z, rest)
    gh_max = float(np.linalg.eigvalsh(stats["gram"])[-1])
    records = [r for r in selected["records"] if r["method"] == "B"]
    expected = {(r, b) for r in (1e-6, 1e-3, 0.1) for b in (1, 16, 256)}
    if len(records) != 9 or {(r["rho"], r["beta"]) for r in records} != expected:
        raise ValueError("incomplete original B grid")
    details = []
    evaluations = 0
    for record in sorted(records, key=lambda r: (r["rho"], r["beta"])):
        fit = record["fit"]
        row = {"id": record["id"], "rho": record["rho"], "beta": record["beta"],
               "original_fit": fit, "original_eligible": record["eligible"],
               "original_candidate_seconds": record["candidate_total_seconds"],
               "original_installed_diagnostics": record.get("installed_diagnostics")}
        if fit.get("failure") is not None or fit.get("final_evaluation_failure") is not None:
            classification = "recorded_solver_or_terminal_evaluation_failure"
        elif fit.get("converged", False):
            classification = "external_original_gradient_gate_passed"
        elif fit.get("iterations", 0) >= 2000:
            classification = "normal_return_at_iteration_cap_external_gate_unmet"
        elif fit.get("closure_evaluations", 0) >= 9996:
            classification = "normal_return_at_closure_cap_external_gate_unmet"
        else:
            classification = "normal_early_return_external_gate_unmet_exact_exit_not_recorded"
        row["classification_from_original_record"] = classification
        row["exact_internal_stop_branch"] = "unavailable: original v5 did not persist optimizer state or line-search trace"
        if "artifact" in record:
            artifact = root / record["artifact"]["file"]
            if sha(artifact) != record["artifact"]["sha256"]:
                raise ValueError("candidate artifact SHA mismatch")
            pins[str(artifact)] = sha(artifact)
            with np.load(artifact, allow_pickle=False) as data:
                delta = data["delta"].copy()
            full_value, full_gradient, regularizer = ce.evaluate(delta, record["rho"], record["beta"])
            evaluations += 1
            value = torch.tensor(delta, dtype=torch.float64, requires_grad=True)
            centered = ce.optimization_loss(value, regularizer, record["beta"])
            centered_gradient, = torch.autograd.grad(centered, value)
            evaluations += 1
            centered_gradient = centered_gradient.detach().numpy()
            denominator = max(1.0, fit.get("initial_gradient_frobenius", 1.0))
            row["terminal_point_independent_recomputation"] = {
                "full_objective": full_value,
                "full_gradient_frobenius": float(np.linalg.norm(full_gradient)),
                "full_relative_gradient": float(np.linalg.norm(full_gradient)) / denominator,
                "optimization_centered_value": float(centered.detach()),
                "optimization_gradient_frobenius": float(np.linalg.norm(centered_gradient)),
                "optimization_gradient_infinity": float(np.max(np.abs(centered_gradient))),
                "optimization_minus_full_gradient_frobenius": float(np.linalg.norm(centered_gradient - full_gradient)),
                "declared_optimizer_infinity_threshold": fit.get("infinity_stop_tolerance"),
                "declared_external_relative_gradient_threshold": 1e-7,
                "optimization_infinity_gate_at_returned_point": bool(
                    np.max(np.abs(centered_gradient)) <= fit.get("infinity_stop_tolerance", -1.0))}
            q = record["beta"] * stats["protected_gram"].copy()
            q.flat[::len(q) + 1] += regularizer
            eigenvalues = np.linalg.eigvalsh(q)
            factor = np.linalg.cholesky(q)
            whitened_h = np.linalg.solve(factor, stats["h"].T).T
            whitened_gram = whitened_h.T @ whitened_h / len(whitened_h)
            whitened_max = float(np.linalg.eigvalsh(whitened_gram)[-1])
            row["training_only_conditioning_diagnostics"] = {
                "lambda": regularizer,
                "fixed_penalty_min_eigenvalue": float(eigenvalues[0]),
                "fixed_penalty_max_eigenvalue": float(eigenvalues[-1]),
                "fixed_penalty_condition_2": float(eigenvalues[-1] / eigenvalues[0]),
                "full_hessian_condition_upper_estimate": float((eigenvalues[-1] + 0.5 * gh_max) / eigenvalues[0]),
                "penalty_whitened_hessian_condition_upper_estimate": 1.0 + 0.5 * whitened_max,
                "scope": "Floating eigensolver estimates of analytic global bounds; not interval-certified and not a measured cause of the recorded stop."}
        details.append(row)
    module = importlib.import_module("torch.optim.lbfgs")
    optimizer_source = pathlib.Path(inspect.getsourcefile(module)).resolve()
    optimizer_bytes = optimizer_source.read_bytes()
    output = pathlib.Path(args.out)
    with open(str(output) + ".lbfgs.py", "xb") as handle:
        handle.write(optimizer_bytes)
    pins[str(optimizer_source)] = hashlib.sha256(optimizer_bytes).hexdigest()
    for path, digest in pins.items():
        if sha(path) != digest:
            raise ValueError("diagnostic input changed while reading")
    if verify_sources(args.source_freeze) != selected["sources"]:
        raise ValueError("frozen sources/environment changed")
    result = {"schema": "pft.natural14m.training-only-stop-diagnostic.v1",
              "source_sha256": sha(__file__), "selection_sha256": args.selection_sha256,
              "checked_input_pins": pins, "all_nine_original_B": details,
              "torch_version": torch.__version__, "torch_git_version": torch.version.git_version,
              "actual_lbfgs_source_path": str(optimizer_source),
              "actual_lbfgs_source_sha256": pins[str(optimizer_source)],
              "extra_objective_gradient_diagnostic_evaluations": evaluations,
              "extra_hessian_vector_products": 0, "extra_optimizer_steps": 0,
              "new_model_forwards": 0, "calibration_loaded": False, "final_test_loaded": False,
              "mutated_original_artifacts": False,
              "diagnostic_seconds_separate_from_original_fit": time.perf_counter() - started,
              "inference_limit": "Original records establish budget/normal-return status. Exact early-exit branch cannot be reconstructed without the original optimizer trace. Conditioning estimates are a hypothesis diagnostic, not causal proof."}
    with open(output, "x", encoding="utf-8") as handle:
        json.dump(result, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"diagnostic_sha256": sha(output), "details": len(details),
                      "lbfgs_sha256": pins[str(optimizer_source)]}, sort_keys=True))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("selection", "selection-sha256", "source-freeze", "worker-source", "out"):
        parser.add_argument("--" + name, required=True)
    run(parser.parse_args())
