"""Fixed-head CE Newton follow-up; no body rerun/body BP or development selection."""
import argparse
import hashlib
import importlib.util
import io
import json
import math
from pathlib import Path
import platform
import time
import zipfile

import numpy as np


HERE = Path(__file__).resolve().parent
PROTOCOL_SHA = "f9e12505a92ed4e6896b0296d0ca3ad98fafad7d5da38f6dd135fe90f3036d49"
OUTPUTS = ["RESULTS.json", "TRACE.json", "HEAD.npz", "CANDIDATE.f64le", "ROW_IDS.json"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def ensure(condition, reason):
    if not condition:
        raise ValueError(reason)


class Head:
    def __init__(self, x, labels, prior):
        self.x, self.labels, self.prior = x, labels, prior
        self.target = np.eye(10)[labels]
        self.costs = {}

    def measured(self, phase, operation, function, *args):
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        try:
            return function(*args)
        finally:
            entry = self.costs.setdefault(phase + "/" + operation, {"calls": 0, "wall_seconds": 0., "cpu_seconds": 0.})
            entry["calls"] += 1
            entry["wall_seconds"] += (time.perf_counter_ns() - wall) / 1e9
            entry["cpu_seconds"] += (time.process_time_ns() - cpu) / 1e9

    def value(self, weights):
        logits = self.x @ weights
        ensure(bool(np.isfinite(logits).all()), "nonfinite logits")
        shifted = logits - logits.max(axis=1, keepdims=True)
        exponential = np.exp(shifted)
        sums = exponential.sum(axis=1)
        ce = np.log(sums) - shifted[np.arange(len(self.labels)), self.labels]
        penalty = float(np.sum((weights - self.prior)**2) / 2)
        objective = float(ce.sum()) + penalty
        ensure(math.isfinite(objective), "nonfinite objective")
        info = {"sum_ce": float(ce.sum()), "mean_ce": float(ce.mean()), "prior_penalty": penalty,
                "regularized_objective": objective, "correct": int(np.sum(logits.argmax(axis=1) == self.labels)),
                "accuracy": float(np.mean(logits.argmax(axis=1) == self.labels)), "rows": len(self.labels)}
        return info, exponential / sums[:, None], logits

    def gradient(self, probability, weights):
        gradient = self.x.T @ (probability - self.target) + weights - self.prior
        ensure(bool(np.isfinite(gradient).all()), "nonfinite gradient")
        return gradient

    def hessian(self, probability):
        covariance = probability[:, :, None] * np.eye(10) - probability[:, :, None] * probability[:, None, :]
        hessian = np.einsum("ni,nj,nab->iajb", self.x, self.x, covariance, optimize=True).reshape(90, 90) + np.eye(90)
        ensure(bool(np.isfinite(hessian).all()), "nonfinite Hessian")
        return hessian

    @staticmethod
    def solve(hessian, gradient):
        lower = np.linalg.cholesky(hessian)
        direction = np.linalg.solve(lower.T, np.linalg.solve(lower, -gradient.ravel()))
        ensure(bool(np.isfinite(direction).all()), "nonfinite Newton direction")
        return direction.reshape(9, 10)


def optimize(head, protocol):
    settings, checks = protocol["optimizer"], protocol["checks"]
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    weights = head.prior.copy()
    value, probability, _ = head.measured("optimization", "objective", head.value, weights)
    trace, trials, solves = [], [], []
    threshold = None
    status = "iteration_limit"
    for iteration in range(settings["max_iterations"] + 1):
        try:
            gradient = head.measured("optimization", "gradient", head.gradient, probability, weights)
            norm = float(np.max(np.abs(gradient)))
            if threshold is None:
                threshold = settings["stationarity_relative"] * (1 + norm)
            trace.append({"accepted_updates": iteration, "gradient_inf": norm,
                          "gradient": gradient.tolist(), "weights": weights.tolist(), **value})
            if norm <= threshold:
                status = "stationary"
                break
            if iteration == settings["max_iterations"]:
                break
            hessian = head.measured("optimization", "hessian", head.hessian, probability)
            direction = head.measured("optimization", "spd_solve", head.solve, hessian, gradient)
            solve_error = float(np.max(np.abs(hessian @ direction.ravel() + gradient.ravel())) / (1 + norm))
            solves.append({"iteration": iteration, "scaled_residual": solve_error,
                           "direction": direction.tolist()})
            ensure(solve_error <= checks["solve_scaled_tolerance"], "Newton solve residual failed")
            slope = float(np.sum(gradient * direction))
            ensure(slope < 0, "Newton direction is not a descent direction")
            accepted = False
            for backtracks in range(settings["max_backtracks"] + 1):
                alpha = settings["shrink"]**backtracks
                candidate = weights + alpha * direction
                try:
                    proposed, candidate_p, _ = head.measured("optimization", "objective", head.value, candidate)
                except (ValueError, FloatingPointError) as error:
                    trials.append({"iteration": iteration, "alpha": alpha, "error": str(error), "accepted": False})
                    raise
                bound = value["regularized_objective"] + settings["armijo_c"] * alpha * slope
                accepted = proposed["regularized_objective"] <= bound
                trials.append({"iteration": iteration, "alpha": alpha, "backtracks": backtracks,
                               "objective": proposed["regularized_objective"], "armijo_bound": bound,
                               "accepted": bool(accepted)})
                if accepted:
                    weights, value, probability = candidate, proposed, candidate_p
                    break
            if not accepted:
                status = "line_search_failed"
                break
        except (ValueError, FloatingPointError, np.linalg.LinAlgError) as error:
            status = "arithmetic_failed: " + str(error)
            break
    timing = {"wall_seconds": (time.perf_counter_ns() - wall) / 1e9,
              "cpu_seconds": (time.process_time_ns() - cpu) / 1e9}
    return weights, {"status": status, "threshold": threshold, "states": trace,
                     "trials": trials, "solves": solves, "optimization_envelope": timing}


def derivative_checks(head, endpoint, protocol):
    direction = np.sin(np.arange(1, 91, dtype=float)).reshape(9, 10)
    direction /= np.linalg.norm(direction)
    records = []
    for name, weights in [("initial", head.prior), ("endpoint", endpoint)]:
        _, probability, _ = head.measured("validation", "objective", head.value, weights)
        gradient = head.measured("validation", "gradient", head.gradient, probability, weights)
        hessian = head.measured("validation", "hessian", head.hessian, probability)
        predicted = float(np.sum(gradient * direction))
        product = hessian @ direction.ravel()
        for step in [1e-5, 5e-6]:
            high, phigh, _ = head.measured("validation", "objective", head.value, weights + step * direction)
            low, plow, _ = head.measured("validation", "objective", head.value, weights - step * direction)
            ghigh = head.measured("validation", "gradient", head.gradient, phigh, weights + step * direction)
            glow = head.measured("validation", "gradient", head.gradient, plow, weights - step * direction)
            fd = (high["regularized_objective"] - low["regularized_objective"]) / (2 * step)
            vector_fd = ((ghigh - glow) / (2 * step)).ravel()
            first = abs(fd - predicted) / (1 + abs(predicted))
            second = float(np.max(np.abs(vector_fd - product)) / (1 + np.max(np.abs(product))))
            records.append({"point": name, "step": step, "gradient_scaled_error": first,
                            "hessian_vector_scaled_error": second,
                            "passed": first <= protocol["checks"]["gradient_scaled_tolerance"]
                            and second <= protocol["checks"]["hessian_vector_scaled_tolerance"]})
    return records


def postprocess(head, endpoint, protocol, trace, blobs, decoder, saved_fit, bag):
    checks, measured = bag["checks"], bag["methods"]
    records = derivative_checks(head, endpoint, protocol)
    checks["directional_derivatives"] = records
    dev_x, dev_labels, saved_dev = decoder.read_features(blobs["development_features"],
        decoder.fixture_labels(blobs["development_input"], 1495), list(range(1495)))
    bag["row_ids"]["development"] = saved_dev["ids"]
    development = Head(dev_x, dev_labels, head.prior)
    bag["development_costs"] = development.costs
    for name, weights in [("baseline", head.prior), ("endpoint", endpoint)]:
        measured[name] = {}
        for split, evaluator, saved in [("fit", head, saved_fit), ("development", development, saved_dev)]:
            info, _, logits = evaluator.measured("reporting", "objective", evaluator.value, weights)
            measured[name][split] = info
            if name == "baseline":
                error = float(np.max(np.abs(logits - saved["logits"])))
                checks[split + "_baseline_logit_max_abs_error"] = error
                ensure(error <= protocol["checks"]["baseline_logit_tolerance"], "baseline logit reproduction failed")
                ensure(np.array_equal(logits.argmax(axis=1), saved["predictions"]), "baseline predictions differ")
    _, probability, _ = head.measured("validation", "objective", head.value, endpoint)
    final_gradient = head.measured("validation", "gradient", head.gradient, probability, endpoint)
    checks["endpoint_gradient_inf"] = float(np.max(np.abs(final_gradient)))
    checks["stationarity_passed"] = checks["endpoint_gradient_inf"] <= trace["threshold"]
    checks["all_accepted_trials_satisfy_armijo"] = all(
        row["objective"] <= row["armijo_bound"] for row in trace["trials"] if row["accepted"])
    return (trace["status"] == "stationary" and checks["stationarity_passed"]
            and all(row["passed"] for row in records) and checks["all_accepted_trials_satisfy_armijo"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True,
                        help="Restored original RAW_RESULTS.zip outside the source tree")
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    ensure(not any((args.out / name).exists() for name in OUTPUTS), "use a fresh output directory")
    protocol_bytes = (HERE / "PROTOCOL.json").read_bytes()
    ensure(sha(protocol_bytes) == PROTOCOL_SHA, "sealed protocol changed")
    protocol = json.loads(protocol_bytes)
    parent = HERE.parent / "frozen_readout_rls_20261222"
    for name, key in [("run.py", "decoder_sha256"), ("PROTOCOL.json", "parent_protocol_sha256"),
                      ("RESULTS.json", "parent_results_sha256")]:
        ensure(sha((parent / name).read_bytes()) == protocol[key], "parent identity mismatch: " + name)
    prior_protocol = json.loads((parent / "PROTOCOL.json").read_bytes())
    previous = json.loads((parent / "RESULTS.json").read_bytes())
    spec = importlib.util.spec_from_file_location("frozen_readout_decoder", parent / "run.py")
    decoder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(decoder)
    archive_bytes = args.archive.read_bytes()
    ensure(sha(archive_bytes) == protocol["archive_sha256"], "archive identity mismatch")
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        blobs = {role: archive.read(name) for role, name in prior_protocol["members"].items()}
    for role, data in blobs.items():
        ensure(sha(data) == previous["inputs_and_original_sources"][role]["sha256"], "member mismatch: " + role)
    initial = blobs["initializer"]
    ensure(len(initial) == 166 * 8 and initial == blobs["pinned_initializer"], "initializer mismatch")
    prior = np.frombuffer(initial, dtype="<f8")[76:].reshape(9, 10).copy()
    x, labels, saved_fit = decoder.read_features(blobs["fit_features"],
        decoder.fixture_labels(blobs["fit_input"], 5999), [(37 * i + 17) % 1000 for i in range(256)])
    head = Head(x, labels, prior)
    endpoint, trace = optimize(head, protocol)
    candidate = initial[:608] + endpoint.astype("<f8").tobytes()
    ensure(len(candidate) == 166 * 8 and candidate[:608] == initial[:608], "body bytes changed")
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "CANDIDATE.f64le").write_bytes(candidate)
    (args.out / "TRACE.json").write_text(json.dumps(trace, indent=2, allow_nan=False) + "\n")
    np.savez(args.out / "HEAD.npz", baseline=prior, endpoint=endpoint)
    # Persist the last accepted state before any post-fit check can fail.
    bag = {"methods": {}, "checks": {"body_bytes_unchanged": True},
           "development_costs": {}, "row_ids": {"fit": saved_fit["ids"], "development": []}}
    try:
        passed = postprocess(head, endpoint, protocol, trace, blobs, decoder, saved_fit, bag)
    except Exception as error:
        passed = False
        bag["checks"]["postprocessing_failure"] = {"type": type(error).__name__, "reason": str(error)}
    measured, checks = bag["methods"], bag["checks"]
    (args.out / "ROW_IDS.json").write_text(json.dumps(bag["row_ids"]) + "\n")
    result = {
        "schema": "hepta.hcsn.frozen-readout-ce-newton.results.v1", "date": protocol["date"], "passed": passed,
        "protocol_sha256": PROTOCOL_SHA, "script_sha256": sha(Path(__file__).read_bytes()),
        "decoder_sha256": protocol["decoder_sha256"], "parent_results_sha256": protocol["parent_results_sha256"],
        "archive_sha256": sha(archive_bytes), "inputs_and_original_sources": previous["inputs_and_original_sources"],
        "environment": {"python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform()},
        "optimizer": {"status": trace["status"], "stationarity_threshold": trace["threshold"],
                      "accepted_updates": sum(bool(row["accepted"]) for row in trace["trials"]),
                      "line_search_queries": len(trace["trials"]), "optimization_envelope": trace["optimization_envelope"]},
        "methods": measured, "checks": checks, "head_costs": head.costs,
        "development_reporting_costs": bag["development_costs"], "scope": protocol["scope"],
        "timing_scope": protocol["timing_scope"],
        "development_objective_scope": "Diagnostic CE sum plus the same prior penalty; never optimized or selected",
        "artifacts": {name: {"bytes": (args.out / name).stat().st_size, "sha256": sha((args.out / name).read_bytes())}
                      for name in OUTPUTS if name != "RESULTS.json"},
    }
    (args.out / "RESULTS.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"passed": passed, "optimizer": result["optimizer"], "methods": measured,
                      "checks": checks, "head_costs": head.costs}, allow_nan=False))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
