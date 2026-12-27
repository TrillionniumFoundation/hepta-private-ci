"""One frozen CPU experiment; retains the complete finite-grid evidence."""

import argparse
import hashlib
import importlib.util
import json
import platform
import time
import traceback
from pathlib import Path

import mpmath as mp
import numpy as np
import scipy

import bounds
import reference
from volterra import PARAMETER_NAMES, apply_delayed, solve

ROOT = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_sources():
    manifest = json.loads((ROOT / "FROZEN_SOURCES.json").read_text())
    records = [{"path": entry["path"], "sha256": sha(ROOT / entry["path"]),
                "expected_sha256": entry["sha256"]} for entry in manifest["files"]]
    if not all(row["sha256"] == row["expected_sha256"] for row in records):
        raise ValueError("frozen source identity mismatch")
    return records


def plain(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(type(value).__name__)


def write_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, default=plain, indent=2, allow_nan=False) + "\n")
    temporary.replace(path)


def compare(actual, expected, atol, rtol):
    actual, expected = np.asarray(actual), np.asarray(expected)
    error = np.abs(actual - expected)
    finite = bool(np.isfinite(actual).all() and np.isfinite(expected).all())
    if not finite:
        return {"maximum_absolute_error": None, "maximum_scaled_error": None,
                "finite": False, "passed": False}
    scaled = error / (atol + rtol * np.abs(expected))
    return {"maximum_absolute_error": float(np.max(error)),
            "maximum_scaled_error": float(np.max(scaled)), "finite": finite,
            "passed": finite and bool(np.all(scaled <= 1))}


def bound_check(error, majorant, actual, expected, protocol):
    error, actual, expected = np.asarray(error), np.asarray(actual), np.asarray(expected)
    if not all(np.isfinite(value).all() for value in (error, actual, expected, np.asarray(majorant))):
        return {"passed": False, "reason": "nonfinite bound-comparison input",
                "maximum_absolute_error": None, "maximum_scaled_error": None}
    scale = 1 + np.max(np.abs(actual), axis=0) + np.max(np.abs(expected), axis=0)
    guard = protocol["bound_roundoff_guard_in_eps"] * np.finfo(float).eps * scale
    limit = np.asarray(majorant) + guard
    return {"maximum_absolute_error": np.max(np.abs(error), axis=0),
            "real_arithmetic_majorant": majorant, "floating_comparison_guard": guard,
            "maximum_scaled_error": float(np.max(np.abs(error) / limit)),
            "passed": bool(np.isfinite(error).all() and np.isfinite(limit).all()
                           and np.all(np.abs(error) <= limit))}


def grid_record(parameters, steps, protocol, arrays, prefix):
    discrete = solve(parameters, steps)
    exact = reference.evaluate(parameters, discrete["times"])
    majorants = bounds.evaluate(parameters, steps)
    h, delay, kernel = discrete["step"], discrete["delay"], discrete["kernel"]
    defect = discrete["source"] + apply_delayed(exact["flux"], kernel, h, delay) - exact["flux"]
    defect_gradient = (discrete["source_gradient"]
                       + apply_delayed(exact["flux_gradient"], kernel, h, delay)
                       - exact["flux_gradient"])
    for p in range(4):
        defect_gradient[:, p] += apply_delayed(exact["flux"], discrete["kernel_gradient"][:, p], h, delay)
    error = discrete["flux"] - exact["flux"]
    gradient_error = discrete["flux_gradient"] - exact["flux_gradient"]
    residual = error - apply_delayed(error, kernel, h, delay) - defect
    gradient_residual = gradient_error - apply_delayed(gradient_error, kernel, h, delay) - defect_gradient
    for p in range(4):
        gradient_residual[:, p] -= apply_delayed(error, discrete["kernel_gradient"][:, p], h, delay)
    checks = {}
    for name in ("flux", "count", "flux_gradient", "count_gradient"):
        difference = discrete[name] - exact[name]
        checks[name] = bound_check(difference, majorants[name + "_error_bound"], discrete[name], exact[name], protocol)
        arrays[prefix + "_" + name] = discrete[name]
        arrays[prefix + "_reference_" + name] = exact[name]
    for name, value, scale in (("defect", defect, exact["flux"]),
                               ("defect_gradient", defect_gradient, exact["flux_gradient"])):
        checks[name] = bound_check(value, majorants[name + "_bound"], scale, scale, protocol)
        arrays[prefix + "_" + name] = value
    for name, value in (("resolvent_identity", residual), ("tangent_resolvent_identity", gradient_residual)):
        checks[name] = compare(value, np.zeros_like(value), protocol["resolvent_identity_atol"], 0)
        arrays[prefix + "_" + name] = value
    checks["operator_row_norm"] = {"actual": discrete["operator_row_norm"],
                                   "majorant": majorants["operator_row_norm_bound"],
                                   "passed": discrete["operator_row_norm"] <= majorants["operator_row_norm_bound"]}
    checks["nonnegative_flux_count"] = {"passed": bool(np.min(discrete["flux"]) >= 0
                                                        and np.min(discrete["count"]) >= 0)}
    arrays[prefix + "_times"] = discrete["times"]
    arrays[prefix + "_source"] = discrete["source"]
    arrays[prefix + "_kernel"] = kernel
    arrays[prefix + "_source_gradient"] = discrete["source_gradient"]
    arrays[prefix + "_kernel_gradient"] = discrete["kernel_gradient"]
    arrays[prefix + "_reference_flux_time_derivative"] = exact["flux_time_derivative"]
    return {"kind": "grid", "prefix": prefix, "parameters": parameters, "steps": steps,
            "step": h, "delay": delay, "majorants": majorants, "checks": checks,
            "terminal_count_error_over_h_squared": float((discrete["count"][-1] - exact["count"][-1]) / h ** 2),
            "predicted_terminal_count_leading_coefficient": float(exact["flux_time_derivative"][-1] / 12),
            "passed": all(check["passed"] for check in checks.values())}


def finite_difference_record(parameters, steps, p, protocol, arrays, prefix):
    increment = protocol["finite_difference_increment"]
    plus, minus = list(parameters), list(parameters)
    plus[p] += increment
    minus[p] -= increment
    positive, negative, base = solve(plus, steps), solve(minus, steps), solve(parameters, steps)
    positive_values = np.column_stack((positive["flux"], positive["count"]))
    negative_values = np.column_stack((negative["flux"], negative["count"]))
    difference = (positive_values - negative_values) / (2 * increment)
    tangent = np.column_stack((base["flux_gradient"][:, p], base["count_gradient"][:, p]))
    for name, value in (("plus", positive_values), ("minus", negative_values),
                        ("central_difference", difference), ("tangent", tangent)):
        arrays[prefix + "_" + name] = value
    check = compare(tangent, difference, protocol["finite_difference_atol"], protocol["finite_difference_rtol"])
    return {"kind": "finite_difference", "prefix": prefix, "parameters": parameters,
            "steps": steps, "parameter": PARAMETER_NAMES[p], "increment": increment,
            "plus_parameters": plus, "minus_parameters": minus, "check": check, "passed": check["passed"]}


def precision_record(parameters, horizon, protocol, high_precision, arrays, prefix):
    values = [mp.mpf(float(v)) for v in parameters]
    values[-1] = mp.mpf(float(horizon))
    exact_mp = high_precision.statistics(values)
    mp_values = [exact_mp["intensity"], exact_mp["mean_count"]]
    for name in ("intensity", "mean_count"):
        for p in range(4):
            def varying(value):
                changed = list(values)
                changed[p] = value
                return high_precision.statistics(changed)[name]
            mp_values.append(mp.diff(varying, values[p]))
    expected = np.array([float(v) for v in mp_values])
    actual_result = reference.evaluate(parameters, np.array([horizon]))
    actual = np.concatenate(([actual_result["flux"][0], actual_result["count"][0]],
                             actual_result["flux_gradient"][0], actual_result["count_gradient"][0]))
    arrays[prefix + "_actual"] = actual
    arrays[prefix + "_reference"] = expected
    check = compare(actual, expected, protocol["arbitrary_precision_atol"], protocol["arbitrary_precision_rtol"])
    return {"kind": "arbitrary_precision", "prefix": prefix, "parameters": parameters,
            "horizon": horizon, "reference_decimal_strings": [mp.nstr(v, protocol["arbitrary_precision_digits"]) for v in mp_values],
            "check": check, "passed": check["passed"]}


def run(protocol_path, output):
    protocol = json.loads(protocol_path.read_text())
    if protocol["schema"] != "hcsn.exact-space-continuum-time.protocol.v1":
        raise ValueError("unexpected protocol")
    if sha(protocol_path) != sha(ROOT / "protocol_v1.json"):
        raise ValueError("supplied protocol bytes differ from the frozen protocol")
    source_before = check_sources()
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    arrays, records = {}, []
    summary = {"schema": "hcsn.exact-space-continuum-time.result.v1", "protocol_sha256": sha(protocol_path),
               "source_manifest_sha256": sha(ROOT / "FROZEN_SOURCES.json"), "source_before": source_before,
               "environment": {"python": platform.python_version(), "numpy": np.__version__,
                               "scipy": scipy.__version__, "mpmath": mp.__version__},
               "records": records, "complete": False, "passed": False,
               "scope": protocol["scope"], "parameter_order": protocol["parameter_order"],
               "tangent_order": protocol["tangent_order"]}
    try:
        path = ROOT.parent / "affine_renewal" / "reference.py"
        spec = importlib.util.spec_from_file_location("hcsn_existing_mp_reference", path)
        high_precision = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(high_precision)
        mp.mp.dps = protocol["arbitrary_precision_digits"]
        for drift_index, drift in enumerate(protocol["drifts"]):
            parameters = list(protocol["base_parameters"])
            parameters[2] = drift
            for steps in protocol["steps"]:
                records.append(grid_record(parameters, steps, protocol, arrays, f"grid_d{drift_index}_n{steps}"))
            for steps in protocol["finite_difference_steps"]:
                for p in range(4):
                    records.append(finite_difference_record(parameters, steps, p, protocol, arrays,
                                                            f"fd_d{drift_index}_n{steps}_p{p}"))
            for index, horizon in enumerate(protocol["arbitrary_precision_times"]):
                records.append(precision_record(parameters, horizon, protocol, high_precision, arrays,
                                                f"mp_d{drift_index}_t{index}"))
        summary["source_after"] = check_sources()
        counts = {kind: sum(record["kind"] == kind for record in records) for kind in protocol["expected_records"]}
        summary["record_counts"] = counts
        summary["complete"] = counts == protocol["expected_records"]
        summary["passed"] = summary["complete"] and all(record["passed"] for record in records)
    except Exception as exc:
        summary["exception"] = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    temporary = output / "arrays.npz.tmp"
    with temporary.open("wb") as handle:
        np.savez_compressed(handle, **arrays)
    temporary.replace(output / "arrays.npz")
    summary["raw_arrays"] = {"name": "arrays.npz", "sha256": sha(output / "arrays.npz"),
                             "bytes": (output / "arrays.npz").stat().st_size, "arrays": len(arrays)}
    summary["elapsed_seconds"] = time.perf_counter() - started
    write_json(output / "summary.json", summary)
    print(json.dumps({"complete": summary["complete"], "passed": summary["passed"], "records": len(records),
                      "elapsed_seconds": summary["elapsed_seconds"], "exception": summary.get("exception")}))
    return summary["passed"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(0 if run(args.protocol, args.output) else 1)
