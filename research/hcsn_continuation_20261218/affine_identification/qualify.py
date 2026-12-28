"""One frozen high-precision inverse qualification, with every outcome saved."""

import argparse
import hashlib
import itertools
import json
import platform
import time
from pathlib import Path

import mpmath as mp
import numpy as np
import scipy

import inverse


def high_precision(parameters, horizon, reset, jacobian=False):
    p = tuple(mp.mpf(float(value)) for value in parameters)
    horizon, reset = mp.mpf(float(horizon)), mp.mpf(float(reset))

    def evaluate(*values):
        x, sigma, refractory, kappa = values
        w = x / (sigma * mp.sqrt(horizon))
        phi = lambda z: mp.exp(-z * z / 2) / mp.sqrt(2 * mp.pi)
        outputs = [kappa * x * x,
                   (1 - w * w) * mp.erfc(w / mp.sqrt(2)) + 2 * w * phi(w),
                   mp.mpf(0), mp.mpf(0)]
        for k in range(6):
            duration, distance = horizon - k * refractory, x + k * reset
            if duration > 0:
                z = distance / (sigma * mp.sqrt(duration))
                outputs[2] += mp.erfc(z / mp.sqrt(2))
                outputs[3] += distance * phi(z) / (sigma * duration ** mp.mpf("1.5"))
        return outputs

    output = np.array([float(value) for value in evaluate(*p)])
    if not jacobian:
        return output
    matrix = mp.matrix(4, 4)
    for row, column in itertools.product(range(4), repeat=2):
        orders = tuple(int(index == column) for index in range(4))
        matrix[row, column] = mp.diff(lambda *values: evaluate(*values)[row], p, orders)
    return output, np.array(matrix.tolist(), dtype=float), float(mp.det(matrix))


def save(output, report):
    temporary = output / "results.tmp"
    temporary.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    temporary.replace(output / "results.json")


def run(protocol_path, output):
    started = time.perf_counter()
    root = protocol_path.parent
    protocol = json.loads(protocol_path.read_text())
    if protocol["status"] != "frozen":
        raise ValueError("frozen protocol required")
    manifest_path = root / protocol["source_manifest"]
    manifest = json.loads(manifest_path.read_text())
    for entry in manifest["files"]:
        if hashlib.sha256((root / entry["path"]).read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError("source hash mismatch")
    output.mkdir(parents=True, exist_ok=False)
    report = {"schema": "hcsn.affine-four-channel-identification-results.v1",
              "status": "running", "records": [],
              "protocol_sha256": hashlib.sha256(protocol_path.read_bytes()).hexdigest(),
              "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
              "versions": {"python": platform.python_version(), "numpy": np.__version__,
                           "scipy": scipy.__version__, "mpmath": mp.__version__}}
    mp.mp.dps = protocol["mpmath_digits"]
    horizon, reset = protocol["horizon"], protocol["reset_margin"]
    rng = np.random.default_rng(protocol["seed"])
    save(output, report)

    def stage(name, function, inputs):
        try:
            result = function()
            record = {"name": name, "case_inputs": inputs, **result}
        except Exception as error:
            record = {"name": name, "case_inputs": inputs, "passed": False,
                      "error": {"type": type(error).__name__, "message": str(error)}}
        report["records"].append(record)
        report["elapsed_seconds"] = time.perf_counter() - started
        save(output, report)

    specification = protocol["recovery_panel"]
    points = list(itertools.product(*zip(specification["lower"], specification["upper"])))
    points.extend(rng.uniform(specification["lower"], specification["upper"],
                              (specification["random_count"], 4)))
    for index, point in enumerate(points):
        def recovery(point=np.asarray(point)):
            values, jacobian, expected_det = high_precision(point, horizon, reset, True)
            recovered, diagnostics = inverse.invert(values, horizon, reset)
            error = np.abs(recovered - point)
            actual_det = inverse.determinant(point, horizon, reset)
            determinant_error = abs(actual_det / expected_det - 1)
            return {"parameters": point.tolist(), "observations": values.tolist(),
                    "recovered": recovered.tolist(), "absolute_errors": error.tolist(),
                    "jacobian": jacobian.tolist(), "condition_number_2": float(np.linalg.cond(jacobian)),
                    "formula_determinant": actual_det, "reference_determinant": expected_det,
                    "determinant_relative_error": determinant_error, "diagnostics": diagnostics,
                    "passed": bool(error.max() <= specification["parameter_absolute_tolerance"]
                                   and determinant_error <= specification["determinant_relative_tolerance"])}
        stage(f"recovery_{index:03d}", recovery, {"parameters": np.asarray(point).tolist()})

    derivative = protocol["inverse_derivative_panel"]
    points = rng.uniform(derivative["lower"], derivative["upper"], (derivative["random_count"], 4))
    for index, point in enumerate(points):
        def derivative_case(point=point):
            values, jacobian, _ = high_precision(point, horizon, reset, True)
            reference = np.linalg.solve(jacobian, np.eye(4))
            numeric = np.zeros((4, 4))
            plus_observations, minus_observations, plus_parameters, minus_parameters = [], [], [], []
            step = derivative["observation_coordinate_step"]
            for column in range(4):
                shift = np.eye(4)[column] * step
                plus = inverse.invert(values + shift, horizon, reset)[0]
                minus = inverse.invert(values - shift, horizon, reset)[0]
                numeric[:, column] = (plus - minus) / (2 * step)
                plus_observations.append((values + shift).tolist())
                minus_observations.append((values - shift).tolist())
                plus_parameters.append(plus.tolist())
                minus_parameters.append(minus.tolist())
            errors = np.abs(numeric - reference)
            scaled = errors / (derivative["absolute_tolerance"]
                               + derivative["relative_tolerance"] * np.abs(reference))
            return {"parameters": point.tolist(), "observations": values.tolist(),
                    "numeric_inverse_jacobian": numeric.tolist(),
                    "reference_inverse_jacobian": reference.tolist(),
                    "reference_forward_jacobian": jacobian.tolist(),
                    "plus_observations_by_column": plus_observations,
                    "minus_observations_by_column": minus_observations,
                    "plus_parameters_by_column": plus_parameters,
                    "minus_parameters_by_column": minus_parameters,
                    "maximum_absolute_error": float(errors.max()),
                    "maximum_scaled_error": float(scaled.max()),
                    "passed": bool(np.isfinite(numeric).all() and np.all(scaled <= 1))}
        stage(f"inverse_derivative_{index:02d}", derivative_case, {"parameters": point.tolist()})

    noise = protocol["noise_panel"]
    for point_index, point in enumerate(noise["points"]):
        for scale in noise["absolute_standard_deviations"]:
            def noise_case(point=np.asarray(point), scale=scale):
                values = high_precision(point, horizon, reset)
                observations = values + rng.normal(0, scale, (noise["draws_each"], 4))
                outcomes = []
                for observation in observations:
                    try:
                        recovered, diagnostics = inverse.invert(observation, horizon, reset)
                        outcomes.append({"observation": observation.tolist(), "accepted": True,
                                         "recovered": recovered.tolist(),
                                         "absolute_errors": np.abs(recovered - point).tolist(),
                                         "diagnostics": diagnostics})
                    except ValueError as error:
                        outcomes.append({"observation": observation.tolist(), "accepted": False,
                                         "rejection": str(error)})
                return {"parameters": point.tolist(), "unperturbed_observations": values.tolist(),
                        "absolute_noise_std": scale,
                        "outcomes": outcomes, "passed": len(outcomes) == noise["draws_each"],
                        "scope": "descriptive only; acceptance is not a required outcome"}
            stage(f"noise_{point_index}_{scale:g}", noise_case,
                  {"parameters": list(point), "absolute_noise_std": scale})

    def tail_case():
        point = np.asarray(protocol["known_tail_rejection"])
        values = high_precision(point, horizon, reset)
        try:
            recovered, diagnostics = inverse.invert(values, horizon, reset)
            return {"parameters": point.tolist(), "observations": values.tolist(),
                    "unexpected_recovered": recovered.tolist(), "diagnostics": diagnostics,
                    "passed": False}
        except ValueError as error:
            return {"parameters": point.tolist(), "observations": values.tolist(),
                    "rejection": str(error), "passed": True}
    stage("unresolved_tail_rejection", tail_case, {"parameters": protocol["known_tail_rejection"]})

    def scale_case():
        specification = protocol["two_channel_scale_counterexample"]
        point = np.asarray(specification["point"])
        alpha = specification["alpha"]
        shifted = point * np.array([alpha, alpha, 1, 1 / alpha ** 2])
        first, second = (high_precision(p, horizon, reset) for p in (point, shifted))
        difference = second - first
        return {"parameters": point.tolist(), "scaled_parameters": shifted.tolist(),
                "observations": first.tolist(), "scaled_observations": second.tolist(),
                "difference": difference.tolist(),
                "passed": bool(np.max(np.abs(difference[:2])) <= 1e-14
                               and np.max(np.abs(difference[2:])) > 1e-3)}
    stage("two_channel_scale_ambiguity", scale_case, protocol["two_channel_scale_counterexample"])
    unchanged = all(hashlib.sha256((root / entry["path"]).read_bytes()).hexdigest() == entry["sha256"]
                    for entry in manifest["files"])
    report.update({"status": "complete", "frozen_identity_after": unchanged,
                   "passed": unchanged and all(row["passed"] for row in report["records"]),
                   "elapsed_seconds": time.perf_counter() - started})
    save(output, report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    result = run(arguments.protocol.resolve(), arguments.output)
    print(json.dumps({"passed": result["passed"], "records": len(result["records"]),
                      "failed": [row["name"] for row in result["records"] if not row["passed"]],
                      "elapsed_seconds": result["elapsed_seconds"]}, indent=2))
    raise SystemExit(0 if result["passed"] else 2)
