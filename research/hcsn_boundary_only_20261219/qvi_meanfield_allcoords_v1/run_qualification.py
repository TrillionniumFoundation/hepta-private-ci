"""All controller-coordinate checks of unchanged meanfield v2, after publication."""

import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import time
import traceback

import numpy as np
import scipy


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PREFIX = "research/hcsn_boundary_only_20261219/"
PINNED = {
    PREFIX + "qvi_meanfield_v2/meanfield.py": "d57508a3188a6e7022506be79a9778f424bba27b16c9464d0a564965789e6126",
    PREFIX + "qvi_meanfield_v2/nonlinear.py": "762c471b58530c019545c82ac143ab87529c96014020dcfb0289e867a0c84cad",
    PREFIX + "qvi_boundary_layer.py": "5b5305d000ced35988733901c4f42bf2aa0e2198377fe12eee3d29d768d5eed8",
    "research/hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/two_regime.py": "2ec03b120dd68adecea24982c7c10ac9d4f37f5b3d9910ddb829495c2739d8a6",
    "research/hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/stationary_reset_qvi.py": "34e394e63b1c1d91d8aa43d244ffa23d115abdc337e96dd99cc408f12798fead",
}
SOURCE_PATHS = [*PINNED, PREFIX + "qvi_meanfield_allcoords_v1/run_qualification.py",
                PREFIX + "qvi_meanfield_allcoords_v1/QUALIFICATION_PROTOCOL.json"]


def serial(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {key: serial(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(item) for item in value]
    return value


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(serial(value), stream, allow_nan=False, separators=(",", ":"))
        stream.write("\n")


def qualification(model, case, directory, protocol):
    start = time.perf_counter()
    config = copy.deepcopy(case)
    setup_start = time.perf_counter()
    config["initial_centers"] = [model.layer().inverse_boundary(physics, b)["center"]
                                 for physics, b in zip(case["physics"], case["initial_boundaries"])]
    setup_seconds = time.perf_counter() - setup_start
    theta = model.parameter_vector(config)
    n = len(config["physics"])
    names = ([f"bias[{i}]" for i in range(n)] + [f"call_weights[{i}]" for i in range(n)]
             + [f"risk_weights[{i}]" for i in range(n)]
             + [f"W[{i},{j}]" for i in range(n) for j in range(n)])
    assert len(theta) == len(names) == 3 * n + n * n
    write(directory / "case_input.json", {"config": config, "parameter_names": names,
          "theta": theta, "initial_center_inverse_calls": n,
          "initial_center_setup_seconds": setup_seconds})
    calls = []

    def run(name, params, derivatives):
        write(directory / (name + "_request.json"), {"config": params,
              "intervals": protocol["intervals"], "order": protocol["quadrature_order"],
              "sensitivities": derivatives})
        before = time.perf_counter()
        entry = {"name": name, "completed": False, "derivatives": derivatives}
        result = None
        try:
            result = model.solve(params, protocol["intervals"], protocol["quadrature_order"], sensitivities=derivatives)
            entry["numerical_seconds"] = time.perf_counter() - before
            entry["history_evaluations"] = result["history_evaluations"]
            write(directory / (name + ".json"), result)
            entry["completed"] = True
        except Exception as error:
            entry["numerical_seconds"] = time.perf_counter() - before
            entry["failure"] = {"type": type(error).__name__, "message": str(error),
                                "traceback": traceback.format_exc()}
            write(directory / (name + "_failure.json"), {**entry["failure"],
                  "partial_trace": getattr(error, "partial_trace", None)})
        entry["call_and_persistence_seconds"] = time.perf_counter() - before
        write(directory / (name + "_receipt.json"), entry)
        calls.append(entry)
        return result

    base = run("analytic_full_jacobian", config, True)
    comparisons, domain = [], []

    def check_domain(name, trace):
        if trace is None:
            domain.append({"name": name, "passed": False, "reason": "missing trace"})
            return
        tol = protocol["probability_tolerance"]
        flux, moments = np.asarray(trace["flux"]), np.asarray(trace["moments"])
        record = {"name": name, "minimum_flux": float(np.min(flux)),
                  "minimum_moment": float(np.min(moments)),
                  "risk_minus_mass_max": float(np.max(moments[:, :, 2] - moments[:, :, 0])),
                  "maximum_mass_residual": float(np.max(np.abs(trace["mass_residual"]))),
                  "minimum_uniform_gap": float(np.min(trace["uniform_reset_gap_lower"]))}
        record["passed"] = (record["minimum_flux"] >= -tol and record["minimum_moment"] >= -tol
                            and record["risk_minus_mass_max"] <= tol
                            and record["maximum_mass_residual"] <= protocol["mass_tolerance"]
                            and record["minimum_uniform_gap"] > 0
                            and all(row["admitted"] for row in trace["records"]))
        domain.append(record)

    check_domain("analytic_full_jacobian", base)
    for k, parameter in enumerate(names):
        for step_index, step in enumerate(protocol["difference_steps"]):
            delta = float(step * max(1.0, abs(theta[k])))
            perturbation = np.zeros_like(theta)
            perturbation[k] = delta
            label = f"coordinate_{k:02d}_step_{step_index}"
            plus = run(label + "_plus", model.with_parameters(config, theta + perturbation), False)
            minus = run(label + "_minus", model.with_parameters(config, theta - perturbation), False)
            check_domain(label + "_plus", plus)
            check_domain(label + "_minus", minus)
            record = {"coordinate": k, "parameter": parameter, "step_index": step_index,
                      "nominal_step": step, "actual_step": delta, "passed": False, "arrays": {}}
            if base is not None and plus is not None and minus is not None:
                for key, jacobian in zip(protocol["observation_keys"], protocol["derivative_keys"]):
                    analytic = np.asarray(base[jacobian])[..., k]
                    difference = (np.asarray(plus[key]) - np.asarray(minus[key])) / (2 * delta)
                    error = np.abs(analytic - difference)
                    allowance = protocol["absolute_gradient_tolerance"] + protocol["relative_gradient_tolerance"] * np.abs(analytic)
                    passed = bool(np.isfinite(error).all() and np.all(error <= allowance))
                    record["arrays"][key] = {"analytic": analytic, "finite_difference": difference,
                                            "maximum_absolute_error": float(np.max(error)),
                                            "maximum_budget_ratio": float(np.max(error / allowance)),
                                            "element_count": int(analytic.size), "passed": passed}
                record["passed"] = all(item["passed"] for item in record["arrays"].values())
            write(directory / (label + "_comparison.json"), record)
            comparisons.append({key: value for key, value in record.items() if key != "arrays"})
            comparisons[-1]["array_summaries"] = {key: {name: value for name, value in item.items()
                                                       if name not in ("analytic", "finite_difference")}
                                                  for key, item in record["arrays"].items()}
    report = {"case": case["name"], "parameter_count": len(theta), "parameter_names": names,
              "coordinate_step_checks": comparisons, "domains": domain, "calls": calls,
              "planned_calls": 1 + 2 * len(theta) * len(protocol["difference_steps"]),
              "initial_center_inverse_calls": n, "initial_center_setup_seconds": setup_seconds,
              "case_wall_seconds": time.perf_counter() - start,
              "numerical_seconds_sum": sum(item["numerical_seconds"] for item in calls),
              "call_and_persistence_seconds_sum": sum(item["call_and_persistence_seconds"] for item in calls)}
    report["passed"] = (len(calls) == report["planned_calls"] and all(item["completed"] for item in calls)
                        and all(item["passed"] for item in comparisons) and all(item["passed"] for item in domain))
    write(directory / "summary.json", report)
    return report


def main():
    start = time.perf_counter()
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads(args.source_manifest.read_text())
    files = {path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest() for path in SOURCE_PATHS}
    if manifest.get("files") != files or not re.fullmatch("[0-9a-f]{40}", manifest.get("source_commit", "")):
        raise ValueError("Exact published source manifest required")
    if any(files[path] != digest for path, digest in PINNED.items()):
        raise ValueError("Original meanfield dependency changed")
    for path in SOURCE_PATHS:
        original = subprocess.run(["git", "show", manifest["source_commit"] + ":" + path],
                                  cwd=ROOT, capture_output=True, check=True, timeout=30).stdout
        if original != (ROOT / path).read_bytes():
            raise ValueError("Source differs from actual published Git object: " + path)
    protocol = json.loads((HERE / "QUALIFICATION_PROTOCOL.json").read_text())
    args.output.mkdir(parents=True, exist_ok=False)
    snapshot = args.output / "source_snapshot"
    for path in SOURCE_PATHS:
        dest = snapshot / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((ROOT / path).read_bytes())
    module_path = snapshot / (PREFIX + "qvi_meanfield_v2/meanfield.py")
    sys.path.insert(0, str(module_path.parent))
    spec = importlib.util.spec_from_file_location("_hcsn_allcoords_meanfield", module_path)
    model = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(model)
    write(args.output / "freeze.json", {"source_manifest": manifest, "protocol": protocol,
          "source_setup_seconds": time.perf_counter() - start,
          "versions": {"python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__}})
    results = []
    for case in protocol["cases"]:
        directory = args.output / case["name"]
        directory.mkdir()
        try:
            results.append(qualification(model, case, directory, protocol))
        except Exception as error:
            failed = {"case": case["name"], "passed": False, "error_type": type(error).__name__,
                      "message": str(error), "traceback": traceback.format_exc()}
            write(directory / "case_failure.json", failed)
            results.append(failed)
    report = {"schema": "hcsn.meanfield.all-coordinate-result.v1", "cases": results,
              "passed": all(case["passed"] for case in results),
              "science_and_persistence_seconds": time.perf_counter() - start,
              "scope": "Full controller-coordinate numerical consistency on two frozen finite collocation cases; no continuum error bound or training comparison."}
    write(args.output / "summary.json", report)
    print(json.dumps({"passed": report["passed"], "cases": [{"case": c["case"], "passed": c["passed"]} for c in results],
                      "science_and_persistence_seconds": report["science_and_persistence_seconds"]}))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
