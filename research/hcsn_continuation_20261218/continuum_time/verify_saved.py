"""Recompute saved continuum-time evidence without executing its scientific sources."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def near(actual, expected, relative=64 * np.finfo(float).eps, absolute=64 * np.finfo(float).eps):
    a, b = np.asarray(actual), np.asarray(expected)
    assert a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all()
    assert np.allclose(a, b, rtol=relative, atol=absolute)
    return float(np.max(np.abs(a - b))) if a.size else 0.0


def sampled_operator(values, kernel, step, delay):
    """Only multiply retained arrays; no recursive solve or kernel evaluation."""
    values, kernel = np.asarray(values), np.asarray(kernel)
    assert values.shape[0] == len(kernel)
    assert np.all(values[0] == 0) and kernel[0] == 0
    result = np.zeros_like(values)
    if values.ndim == 1:
        convolution = np.convolve(values, kernel)
        result[delay:] = step * convolution[:len(values) - delay]
    else:
        for column in range(values.shape[1]):
            convolution = np.convolve(values[:, column], kernel)
            result[delay:, column] = step * convolution[:len(values) - delay]
    return result


def comparison(actual, expected, absolute, relative):
    actual, expected = np.asarray(actual), np.asarray(expected)
    assert actual.shape == expected.shape
    assert np.isfinite(actual).all() and np.isfinite(expected).all()
    error = np.abs(actual - expected)
    scaled = error / (absolute + relative * np.abs(expected))
    return {"maximum_absolute_error": float(error.max()),
            "maximum_scaled_error": float(scaled.max()), "finite": True,
            "passed": bool(np.all(scaled <= 1))}


def recompute_majorants(saved, parameters, steps):
    """Downstream bound arithmetic from retained kernel derivative majorants."""
    horizon, refractory = parameters[5], parameters[4]
    h = horizon / steps
    f, m = np.asarray(saved["kernel_derivative_bounds"]), np.asarray(saved["flux_derivative_bounds"])
    ft = np.asarray(saved["kernel_mixed_derivative_bounds"])
    mt = np.asarray(saved["flux_mixed_derivative_bounds"])
    assert f.shape == m.shape == (3,) and ft.shape == mt.shape == (4, 3)
    assert all(np.isfinite(v).all() and np.all(v >= 0) for v in (f, m, ft, mt))
    depth = math.floor(horizon / refractory)
    assert saved["depth"] == depth
    q = 1 + horizon * h ** 2 * f[2] / 12
    amplification = math.fsum(q ** k for k in range(depth + 1))
    defect = horizon * h ** 2 * (m[2] * f[0] + 2 * m[1] * f[1] + m[0] * f[2]) / 12
    defect_gradient = horizon * h ** 2 * (
        mt[:, 2] * f[0] + 2 * mt[:, 1] * f[1] + mt[:, 0] * f[2]
        + m[2] * ft[:, 0] + 2 * m[1] * ft[:, 1] + m[0] * ft[:, 2]) / 12
    flux = amplification * defect
    flux_gradient = amplification * (defect_gradient + horizon * ft[:, 0] * flux)
    actual = {"operator_row_norm_bound": q, "resolvent_bound": amplification,
              "defect_bound": defect, "defect_gradient_bound": defect_gradient,
              "flux_error_bound": flux,
              "count_error_bound": horizon * flux + horizon * h ** 2 * m[2] / 12,
              "flux_gradient_error_bound": flux_gradient,
              "count_gradient_error_bound": horizon * flux_gradient + horizon * h ** 2 * mt[:, 2] / 12}
    for key, value in actual.items():
        near(value, saved[key])
    return actual


def bound_comparison(error, majorant, actual, expected, protocol, saved):
    error, actual, expected = np.asarray(error), np.asarray(actual), np.asarray(expected)
    guard = protocol["bound_roundoff_guard_in_eps"] * np.finfo(float).eps * (
        1 + np.max(np.abs(actual), axis=0) + np.max(np.abs(expected), axis=0))
    limit = np.asarray(majorant) + guard
    maximum = np.max(np.abs(error), axis=0)
    scaled = float(np.max(np.abs(error) / limit))
    near(maximum, saved["maximum_absolute_error"])
    near(majorant, saved["real_arithmetic_majorant"])
    near(guard, saved["floating_comparison_guard"], absolute=0)
    near(scaled, saved["maximum_scaled_error"], absolute=0)
    passed = bool(np.all(np.abs(error) <= limit))
    assert saved["passed"] is passed and passed
    return {"maximum_absolute_error": maximum.tolist(), "maximum_scaled_error": scaled,
            "majorant": np.asarray(majorant).tolist(), "comparison_guard": guard.tolist()}


def grid_review(row, arrays, protocol):
    prefix, parameters, steps = row["prefix"], row["parameters"], row["steps"]
    h, delay = row["step"], row["delay"]
    assert h == parameters[5] / steps and h * delay == parameters[4]
    consumed = set()

    def take(suffix, shape):
        key = prefix + "_" + suffix
        value = arrays[key]
        assert value.shape == shape and value.dtype == np.float64 and np.isfinite(value).all()
        consumed.add(key)
        return value

    scalar_shape, tangent_shape = (steps + 1,), (steps + 1, 4)
    times = take("times", scalar_shape)
    assert np.array_equal(times, np.arange(steps + 1) * h)
    source, kernel = take("source", scalar_shape), take("kernel", scalar_shape)
    source_gradient, kernel_gradient = take("source_gradient", tangent_shape), take("kernel_gradient", tangent_shape)
    assert source[0] == kernel[0] == 0
    assert np.all(source_gradient[:, 1] == 0) and np.all(kernel_gradient[:, 0] == 0)
    majorants = recompute_majorants(row["majorants"], parameters, steps)
    observed, reference, checks = {}, {}, {}
    for name in ("flux", "count", "flux_gradient", "count_gradient"):
        shape = tangent_shape if name.endswith("gradient") else scalar_shape
        observed[name] = take(name, shape)
        reference[name] = take("reference_" + name, shape)
        assert np.all(observed[name][0] == 0) and np.all(reference[name][0] == 0)
        checks[name] = bound_comparison(observed[name] - reference[name],
                                        row["majorants"][name + "_error_bound"],
                                        observed[name], reference[name], protocol, row["checks"][name])

    flux, exact = observed["flux"], reference["flux"]
    tangent, exact_tangent = observed["flux_gradient"], reference["flux_gradient"]
    assert np.all(flux >= 0) and np.all(observed["count"] >= 0)
    assert row["checks"]["nonnegative_flux_count"]["passed"] is True
    count_from_flux = np.r_[0.0, np.cumsum(h * (flux[:-1] + flux[1:]) / 2)]
    count_tangent = np.vstack((np.zeros(4), np.cumsum(h * (tangent[:-1] + tangent[1:]) / 2, axis=0)))
    count_error = near(count_from_flux, observed["count"])
    count_tangent_error = near(count_tangent, observed["count_gradient"])
    row_norm = h * math.fsum(kernel[1:steps - delay].tolist())
    near(row_norm, row["checks"]["operator_row_norm"]["actual"])
    near(majorants["operator_row_norm_bound"], row["checks"]["operator_row_norm"]["majorant"])
    assert row_norm <= majorants["operator_row_norm_bound"]
    assert row["checks"]["operator_row_norm"]["passed"] is True

    defect = take("defect", scalar_shape)
    defect_gradient = take("defect_gradient", tangent_shape)
    independent_defect = source + sampled_operator(exact, kernel, h, delay) - exact
    independent_defect_gradient = (source_gradient
                                   + sampled_operator(exact_tangent, kernel, h, delay) - exact_tangent)
    for column in range(4):
        independent_defect_gradient[:, column] += sampled_operator(exact, kernel_gradient[:, column], h, delay)
    scale = 1 + max(float(np.max(np.abs(v))) for v in (source_gradient, tangent, exact_tangent))
    arithmetic_tolerance = 256 * np.finfo(float).eps * scale
    defect_agreement = near(independent_defect, defect, absolute=arithmetic_tolerance)
    defect_tangent_agreement = near(independent_defect_gradient, defect_gradient, absolute=arithmetic_tolerance)
    checks["defect"] = bound_comparison(defect, row["majorants"]["defect_bound"],
                                        exact, exact, protocol, row["checks"]["defect"])
    checks["defect_gradient"] = bound_comparison(defect_gradient, row["majorants"]["defect_gradient_bound"],
                                                 exact_tangent, exact_tangent, protocol, row["checks"]["defect_gradient"])
    error, tangent_error = flux - exact, tangent - exact_tangent
    residual = error - sampled_operator(error, kernel, h, delay) - defect
    tangent_residual = tangent_error - sampled_operator(tangent_error, kernel, h, delay) - defect_gradient
    for column in range(4):
        tangent_residual[:, column] -= sampled_operator(error, kernel_gradient[:, column], h, delay)
    identity_reviews = {}
    for name, shape, independent in (("resolvent_identity", scalar_shape, residual),
                                      ("tangent_resolvent_identity", tangent_shape, tangent_residual)):
        saved = take(name, shape)
        agreement = near(independent, saved, absolute=arithmetic_tolerance)
        check = comparison(saved, np.zeros_like(saved), protocol["resolvent_identity_atol"], 0)
        assert check == row["checks"][name] and check["passed"]
        assert np.max(np.abs(independent)) <= protocol["resolvent_identity_atol"]
        identity_reviews[name] = {"saved_error": check["maximum_absolute_error"],
                                  "independent_convolution_error": float(np.max(np.abs(independent))),
                                  "independent_convolution_agreement": agreement}
    time_derivative = take("reference_flux_time_derivative", scalar_shape)
    ratio = float((observed["count"][-1] - reference["count"][-1]) / h ** 2)
    coefficient = float(time_derivative[-1] / 12)
    assert ratio == row["terminal_count_error_over_h_squared"]
    assert coefficient == row["predicted_terminal_count_leading_coefficient"]
    result = {"prefix": prefix, "drift": parameters[2], "steps": steps, "step": h,
              "flux_maximum_error": checks["flux"]["maximum_absolute_error"],
              "count_maximum_error": checks["count"]["maximum_absolute_error"],
              "flux_gradient_maximum_errors": checks["flux_gradient"]["maximum_absolute_error"],
              "count_gradient_maximum_errors": checks["count_gradient"]["maximum_absolute_error"],
              "flux_gradient_maximum_error": max(checks["flux_gradient"]["maximum_absolute_error"]),
              "count_gradient_maximum_error": max(checks["count_gradient"]["maximum_absolute_error"]),
              "terminal_count_error": float(observed["count"][-1] - reference["count"][-1]),
              "terminal_count_absolute_error": float(abs(observed["count"][-1] - reference["count"][-1])),
              "terminal_count_error_over_h_squared": ratio,
              "predicted_terminal_count_leading_coefficient": coefficient,
              "terminal_coefficient_difference": ratio - coefficient,
              "terminal_coefficient_absolute_difference": abs(ratio - coefficient),
              "operator_row_norm": row_norm,
              "count_reconstruction_error": count_error,
              "count_tangent_reconstruction_error": count_tangent_error,
              "defect_convolution_agreement": defect_agreement,
              "defect_tangent_convolution_agreement": defect_tangent_agreement,
              "identity_reviews": identity_reviews, "bound_comparisons": checks,
              "bound_formula_arithmetic_recomputed_from_retained_base_majorants": True}
    return result, consumed


def verify(root, run):
    protocol_path, manifest_path = root / "protocol_v1.json", root / "FROZEN_SOURCES.json"
    protocol, manifest = json.loads(protocol_path.read_text()), json.loads(manifest_path.read_text())
    summary_path, array_path = run / "summary.json", run / "arrays.npz"
    summary = json.loads(summary_path.read_text())
    assert summary["complete"] is True and summary["passed"] is True
    assert summary["protocol_sha256"] == sha(protocol_path)
    assert summary["source_manifest_sha256"] == sha(manifest_path)
    assert summary["parameter_order"] == protocol["parameter_order"]
    assert summary["tangent_order"] == protocol["tangent_order"]
    source_checks = []
    for entry in manifest["files"]:
        path = root / entry["path"]
        assert sha(path) == entry["sha256"]
        if "bytes" in entry:
            assert path.stat().st_size == entry["bytes"]
        source_checks.append({"path": entry["path"], "sha256": entry["sha256"],
                              "bytes": path.stat().st_size, "current_bytes_match_frozen": True})
    expected_sources = {row["path"]: row["sha256"] for row in source_checks}
    assert summary["source_before"] == summary["source_after"]
    for stage in ("source_before", "source_after"):
        assert len(summary[stage]) == len(expected_sources)
        for row in summary[stage]:
            assert row["sha256"] == row["expected_sha256"] == expected_sources[row["path"]]
    static = json.loads((root / "STATIC_REVIEW_SNAPSHOT.json").read_text())
    for row in static["files"]:
        assert sha(root / row["path"]) == row["sha256"]
    assert summary["raw_arrays"]["sha256"] == sha(array_path)
    assert summary["raw_arrays"]["bytes"] == array_path.stat().st_size
    with np.load(array_path, allow_pickle=False) as archive:
        arrays = {key: archive[key] for key in archive.files}
    assert len(arrays) == summary["raw_arrays"]["arrays"] == 564
    assert all(value.dtype == np.float64 and np.isfinite(value).all() for value in arrays.values())

    expected_rows = []
    for index, drift in enumerate(protocol["drifts"]):
        parameters = list(protocol["base_parameters"])
        parameters[2] = drift
        for steps in protocol["steps"]:
            expected_rows.append((f"grid_d{index}_n{steps}", "grid", parameters, steps, None))
        for steps in protocol["finite_difference_steps"]:
            for column in range(4):
                expected_rows.append((f"fd_d{index}_n{steps}_p{column}", "finite_difference", parameters, steps, column))
        for t_index, time_value in enumerate(protocol["arbitrary_precision_times"]):
            expected_rows.append((f"mp_d{index}_t{t_index}", "arbitrary_precision", parameters, None, time_value))
    records = summary["records"]
    assert len(records) == len(expected_rows) == 66
    assert summary["record_counts"] == protocol["expected_records"]
    grids, differences, precision, consumed = [], [], [], set()
    for row, (prefix, kind, parameters, steps, coordinate) in zip(records, expected_rows):
        assert row["prefix"] == prefix and row["kind"] == kind and row["parameters"] == parameters
        assert row["passed"] is True
        if kind == "grid":
            assert row["steps"] == steps
            review, used = grid_review(row, arrays, protocol)
            grids.append(review)
            consumed.update(used)
        elif kind == "finite_difference":
            increment = protocol["finite_difference_increment"]
            assert row["steps"] == steps and row["parameter"] == protocol["tangent_order"][coordinate]
            assert row["increment"] == increment
            plus_parameters, minus_parameters = parameters.copy(), parameters.copy()
            plus_parameters[coordinate] += increment
            minus_parameters[coordinate] -= increment
            assert row["plus_parameters"] == plus_parameters and row["minus_parameters"] == minus_parameters
            keys = [prefix + "_" + suffix for suffix in ("plus", "minus", "central_difference", "tangent")]
            plus, minus, saved_difference, tangent = [arrays[key] for key in keys]
            assert all(value.shape == (steps + 1, 2) for value in (plus, minus, saved_difference, tangent))
            numeric = (plus - minus) / (2 * increment)
            assert np.array_equal(numeric, saved_difference)
            drift_index = protocol["drifts"].index(parameters[2])
            grid_prefix = f"grid_d{drift_index}_n{steps}"
            grid_tangent = np.column_stack((arrays[grid_prefix + "_flux_gradient"][:, coordinate],
                                            arrays[grid_prefix + "_count_gradient"][:, coordinate]))
            assert np.array_equal(tangent, grid_tangent)
            check = comparison(tangent, numeric, protocol["finite_difference_atol"],
                                protocol["finite_difference_rtol"])
            assert check == row["check"] and check["passed"]
            count_errors = []
            h = parameters[5] / steps
            for endpoints in (plus, minus):
                assert np.all(endpoints >= 0) and np.all(endpoints[0] == 0)
                reconstructed = np.r_[0.0, np.cumsum(h * (endpoints[:-1, 0] + endpoints[1:, 0]) / 2)]
                count_errors.append(near(reconstructed, endpoints[:, 1]))
            differences.append({"prefix": prefix, "steps": steps, "parameter": row["parameter"],
                                "raw_central_difference_exact": True, "matches_retained_grid_tangent_exactly": True,
                                "scalar_comparisons": int(tangent.size),
                                "plus_minus_count_reconstruction_errors": count_errors, **check})
            consumed.update(keys)
        else:
            assert row["horizon"] == coordinate
            keys = [prefix + "_actual", prefix + "_reference"]
            actual, reference = [arrays[key] for key in keys]
            assert actual.shape == reference.shape == (10,)
            assert np.array_equal(reference, np.asarray([float(v) for v in row["reference_decimal_strings"]]))
            check = comparison(actual, reference, protocol["arbitrary_precision_atol"],
                                protocol["arbitrary_precision_rtol"])
            assert check == row["check"] and check["passed"]
            drift_index = protocol["drifts"].index(parameters[2])
            grid_prefix = f"grid_d{drift_index}_n128"
            time_index = int(round(coordinate * 128 / parameters[5]))
            assert arrays[grid_prefix + "_times"][time_index] == coordinate
            grid_reference = np.concatenate((
                [arrays[grid_prefix + "_reference_flux"][time_index],
                 arrays[grid_prefix + "_reference_count"][time_index]],
                arrays[grid_prefix + "_reference_flux_gradient"][time_index],
                arrays[grid_prefix + "_reference_count_gradient"][time_index]))
            agreement = near(actual, grid_reference)
            precision.append({"prefix": prefix, "horizon": coordinate,
                              "decimal_string_to_saved_binary64_exact": True,
                              "agreement_with_retained_grid_reference": agreement, **check})
            consumed.update(keys)
    assert consumed == set(arrays)
    assert {"grid": len(grids), "finite_difference": len(differences),
            "arbitrary_precision": len(precision)} == protocol["expected_records"]

    refinement, nonmonotone = [], []
    metric_names = ("flux_maximum_error", "count_maximum_error",
                    "flux_gradient_maximum_error", "count_gradient_maximum_error",
                    "terminal_count_absolute_error", "terminal_coefficient_absolute_difference")
    for drift in protocol["drifts"]:
        rows = [row for row in grids if row["drift"] == drift]
        for previous, current in zip(rows[:-1], rows[1:]):
            ratios = {}
            for name in metric_names:
                before, after = previous[name], current[name]
                ratio = before / after if after else None
                ratios[name] = {"previous": before, "current": after, "ratio": ratio,
                                "log2_ratio": math.log2(ratio) if ratio and ratio > 0 else None}
                if after > before:
                    nonmonotone.append({"drift": drift, "previous_steps": previous["steps"],
                                        "steps": current["steps"], "metric": name,
                                        "previous_error": before, "error": after})
            refinement.append({"drift": drift, "previous_steps": previous["steps"],
                               "steps": current["steps"], "metrics": ratios})
    return {"schema": "hcsn.continuum-time.independent-raw-review.v1", "passed": True,
            "scope": "Retained array/decimal-string arithmetic, independent nonrecursive convolution products and source hashes only; no scientific modules, solve, kernel/reference/bound evaluator, mpmath differentiation or new FD calls executed.",
            "source_commit_reported_by_parent": "691f7eb8ce886fe0d5362bcccb96280a744a16e9",
            "protocol_sha256": sha(protocol_path), "source_manifest_sha256": sha(manifest_path),
            "source_checks": source_checks, "source_before_after_match": True,
            "summary_sha256": sha(summary_path), "arrays_sha256": sha(array_path),
            "arrays_bytes": array_path.stat().st_size, "arrays_count": len(arrays),
            "all_arrays_covered": True, "uncompressed_array_bytes": sum(v.nbytes for v in arrays.values()),
            "review_script_sha256": sha(Path(__file__)),
            "run_environment_from_receipt": summary["environment"],
            "run_elapsed_seconds_from_receipt_not_independently_timed": summary["elapsed_seconds"],
            "records": len(records), "record_counts": protocol["expected_records"],
            "grid_value_and_tangent_scalar_comparisons": sum(10 * (r["steps"] + 1) for r in grids),
            "finite_difference_scalar_comparisons": sum(r["scalar_comparisons"] for r in differences),
            "arbitrary_precision_scalar_comparisons": 10 * len(precision),
            "maximum_fd_absolute_error": max(r["maximum_absolute_error"] for r in differences),
            "maximum_fd_scaled_error": max(r["maximum_scaled_error"] for r in differences),
            "maximum_arbitrary_precision_absolute_error": max(r["maximum_absolute_error"] for r in precision),
            "maximum_arbitrary_precision_scaled_error": max(r["maximum_scaled_error"] for r in precision),
            "maximum_independent_resolvent_identity_error": max(
                r["identity_reviews"]["resolvent_identity"]["independent_convolution_error"] for r in grids),
            "maximum_independent_tangent_identity_error": max(
                r["identity_reviews"]["tangent_resolvent_identity"]["independent_convolution_error"] for r in grids),
            "grid_results": grids, "finite_difference_results": differences,
            "arbitrary_precision_results": precision, "refinement_ratios_descriptive_only": refinement,
            "nonmonotone_refinements_retained": nonmonotone,
            "limitations": ["Base kernel/mixed derivative majorants and continuous reference functions were reviewed symbolically but not numerically reevaluated by this audit.",
                            "The explicit real-arithmetic majorants are conservative, sometimes extremely loose; passing them does not establish a useful target accuracy budget.",
                            "The 512-epsilon comparison guard is not a certified interval-rounding bound.",
                            "Refinement ratios and terminal count asymptotics are descriptive; every coarse and floating-floor reversal is retained.",
                            "Constant coefficients, exact spatial integration, cold state and fixed positive aligned refractory only. No general spatial/feedback/warm-state/r-gradient/GPU/task result follows."]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--run", type=Path)
    arguments = parser.parse_args()
    task_root = arguments.root.resolve()
    report = verify(task_root, arguments.run or task_root / "results/run_v1")
    (task_root / "RAW_REVIEW.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"passed": report["passed"], "records": report["records"],
                      "arrays": report["arrays_count"], "fd_max": report["maximum_fd_absolute_error"],
                      "mp_max": report["maximum_arbitrary_precision_absolute_error"],
                      "nonmonotone_refinements": len(report["nonmonotone_refinements_retained"])}, indent=2))
