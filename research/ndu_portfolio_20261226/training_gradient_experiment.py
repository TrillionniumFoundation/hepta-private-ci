"""Run frozen finite-generator derivative qualification and ablation."""

import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np

import training_gradient as model


def plain(result):
    return {k: v.tolist() if isinstance(v, np.ndarray) else v for k, v in result.items()}


def main():
    root = Path(__file__).resolve().parent
    protocol_raw = (root / "training_gradient_protocol.json").read_bytes()
    protocol = json.loads(protocol_raw)
    for name, digest in protocol["source_sha256"].items():
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest:
            raise ValueError("frozen source changed: " + name)
    start_ns, cpu_start = time.time_ns(), time.process_time()
    if start_ns <= protocol["frozen_unix_ns"]:
        raise ValueError("protocol chronology")
    checks = []
    for scale in protocol["gradient_check_encoder_scales"]:
        parameters = np.array([scale] + [0.8, 1.0, 0.9, 1.1] + [-0.05, 0.05, 0.0, 0.1])
        exact = model.evaluate(parameters, protocol["train_contexts"])
        numerical = model.numerical_gradient(parameters, protocol["train_contexts"])
        error = float(np.max(np.abs(exact["gradient"] - numerical)))
        checks.append({"parameters": parameters.tolist(), "exact": plain(exact),
                       "five_point_gradient": numerical.tolist(), "max_absolute_error": error})
    if max(row["max_absolute_error"] for row in checks) > protocol["gradient_tolerance"]:
        raise ValueError("complete gradient qualification failed")

    def binary_value(theta):
        q = 1.0 / (1.0 + math.exp(-10.0 * theta))
        return theta - math.log1p(q * math.expm1(1.0))

    full_binary_gradient = 1.0 - 5.0 * math.tanh(0.5)
    step = protocol["binary_step"]
    binary = {
        "theta": 0.0, "eta": 1.0, "q": 0.5,
        "outcomes": [0.0, -1.0], "path_gradient": 1.0,
        "complete_gradient": full_binary_gradient, "before_ce": binary_value(0.0),
        "path_step_ce": binary_value(step),
        "complete_step_ce": binary_value(step * full_binary_gradient),
    }
    rows = []
    for seed in protocol["initialization_seeds"]:
        rng = np.random.default_rng(seed)
        initial = np.concatenate((rng.uniform(0.3, 0.7, 1), rng.uniform(0.6, 1.0, 4), rng.uniform(-0.1, 0.1, 4)))
        row = {
            "seed": seed, "initial_parameters": initial.tolist(),
            "initial_train": plain(model.evaluate(initial, protocol["train_contexts"])),
            "initial_evaluation": plain(model.evaluate(initial, protocol["evaluation_contexts"])),
            "methods": {},
        }
        for method in protocol["methods"]:
            parameters, trajectory = model.train(initial, protocol["train_contexts"], method, protocol["steps"], protocol["learning_rate"])
            row["methods"][method] = {
                "parameters": parameters.tolist(), "trajectory": trajectory,
                "train": plain(model.evaluate(parameters, protocol["train_contexts"])),
                "evaluation": plain(model.evaluate(parameters, protocol["evaluation_contexts"])),
            }
        rows.append(row)
    summary = {}
    for method in protocol["methods"]:
        summary[method] = {
            key: float(np.mean([r["methods"][method]["evaluation"][key] for r in rows]))
            for key in ("ce", "mean_quality", "mean_failure_probability", "mean_squared_output_error")
        }
    differences = [r["methods"]["full"]["evaluation"]["ce"]
                   - r["methods"]["frozen_probability"]["evaluation"]["ce"] for r in rows]
    output = {
        "schema": "hepta.ndu.finite-generator-full-gradient.v1",
        "protocol_sha256": hashlib.sha256(protocol_raw).hexdigest(),
        "source_sha256": protocol["source_sha256"],
        "started_unix_ns": start_ns, "finished_unix_ns": time.time_ns(),
        "cpu_seconds": time.process_time() - cpu_start,
        "numeric_profile": {"numpy": np.__version__, "dtype": "binary64"},
        "gradient_checks": checks, "binary_counterexample": binary,
        "initializations": rows, "summary": summary,
        "paired_evaluation_ce_difference": differences,
        "all_initializations_full_ce_greater": all(v > 0 for v in differences),
        "scope": "exact finite scalar example; no population generalization or natural-media claim",
    }
    destination = root / "training_gradient_results.json"
    if destination.exists():
        raise ValueError("refusing to overwrite a recorded experiment")
    destination.write_text(json.dumps(output, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps({"summary": summary, "binary": binary,
                      "max_gradient_error": max(r["max_absolute_error"] for r in checks),
                      "paired_differences": differences, "cpu_seconds": output["cpu_seconds"]}, indent=2))


if __name__ == "__main__":
    main()
