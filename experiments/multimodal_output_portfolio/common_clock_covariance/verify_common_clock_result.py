"""Verify a retained result using standard-library arithmetic; never resample."""
from __future__ import annotations

import argparse
from fractions import Fraction as Q
import hashlib
import json
import math
from pathlib import Path
import zipfile


def verify(root: Path, archive_path: Path) -> dict:
    archive_bytes = archive_path.read_bytes()
    with zipfile.ZipFile(archive_path) as archive:
        assert archive.testzip() is None
        manifest = json.loads(archive.read("ARTIFACT_MANIFEST.json"))
        assert set(archive.namelist()) == set(manifest["files"]) | {"ARTIFACT_MANIFEST.json"}
        for name, info in manifest["files"].items():
            raw = archive.read(name)
            assert len(raw) == info["bytes"]
            assert hashlib.sha256(raw).hexdigest() == info["sha256"]
            assert raw == (root / name).read_bytes()
    result = json.loads((root / "results.json").read_bytes())
    status = json.loads((root / "RUN_STATUS.json").read_bytes())
    delivery = json.loads((root / "DELIVERY.json").read_bytes())
    source_sha = "896df468af140f2b319a0986246c1c7658ea49c9e99b4aa02144411d3366f01e"
    protocol_sha = "7724ea8a7b667f4cdc4a4966669b25b6262c9b82de2adccf903cb082aafc46b1"
    assert hashlib.sha256((root / "ndu_common_noise_calibration.py").read_bytes()).hexdigest() == source_sha
    assert hashlib.sha256((root / "PROTOCOL.md").read_bytes()).hexdigest() == protocol_sha
    assert status["source_commit"] == "2433677a75b87d8627fc5666cdbf994b59f556f9"
    assert result["source_sha256"] == status["source_sha256"] == source_sha
    assert status["protocol_sha256"] == protocol_sha
    assert status["scientific_complete"] and status["scientific_dispatches"] == 1
    assert status["child_exit_code"] == 0 and not status["timed_out"]
    assert status["protocol_attempt_number"] == 2 and status["scientific_retries"] == 0
    assert hashlib.sha256(archive_bytes).hexdigest() == delivery["archive_sha256"]
    assert len(archive_bytes) == delivery["archive_bytes"]
    assert result["sampling"] == {"seed": 20261218, "count_per_condition": 65536, "duration": 0.05}
    assert result["natural_media_calibration"] is False and result["model_training_performed"] is False
    comparisons = 0

    def close(actual, expected):
        nonlocal comparisons
        comparisons += 1
        assert math.isfinite(float(actual)) and math.isfinite(float(expected))
        assert math.isclose(float(actual), float(expected), rel_tol=5e-13, abs_tol=5e-13), (actual, expected)

    def equal(actual, expected):
        nonlocal comparisons
        comparisons += 1
        assert actual == expected, (actual, expected)

    nu = 65535
    x = math.log(1200)
    close(result["confidence"]["tail_x"], x)
    equal(result["confidence"]["family_alpha"], 0.01)
    equal(result["confidence"]["number_of_variances"], 6)
    interval_truth_coverage = {}
    residual_summary = {}
    optimum_summary = {}
    # Independently expand both objectives as c + b*w - a*w*w.
    polynomials = {
        "simultaneous": (Q(-161, 400), Q(457, 200), Q(43, 20)),
        "switching": (Q(-161, 400), Q(57, 200), Q(3, 20)),
    }
    optima = {m: b / (2 * a) for m, (_, b, a) in polynomials.items()}
    for model in ("simultaneous", "switching"):
        rows = result["calibration"][model]["samples"]
        equal([r["weight"] for r in rows], [0.0, 0.5, 1.0])
        cis = []
        interval_truth_coverage[model] = []
        for row in rows:
            w = Q(str(row["weight"]))
            truth = Q(109, 100) - w / 20
            if model == "simultaneous":
                truth += 4 * w * w - 4 * w
            close(row["true_covariance_rate"], truth)
            estimate = row["estimated_covariance_rate"]
            assert estimate >= 0
            ci = [nu * estimate / (nu + 2 * math.sqrt(nu * x) + 2 * x),
                  nu * estimate / (nu - 2 * math.sqrt(nu * x))]
            for actual, expected in zip(row["joint_confidence_interval"], ci):
                close(actual, expected)
            cis.append(ci)
            interval_truth_coverage[model].append(ci[0] <= float(truth) <= ci[1])
        contrast = rows[1]["estimated_covariance_rate"] - (rows[0]["estimated_covariance_rate"] + rows[2]["estimated_covariance_rate"]) / 2
        interval = [cis[1][0] - (cis[0][1] + cis[2][1]) / 2,
                    cis[1][1] - (cis[0][0] + cis[2][0]) / 2]
        truth = -1 if model == "simultaneous" else 0
        row = result["calibration"][model]
        close(row["midpoint_affine_covariance_residual"], contrast)
        for actual, expected in zip(row["residual_joint_confidence_interval"], interval):
            close(actual, expected)
        equal(row["contains_true_residual"], interval[0] <= truth <= interval[1])
        equal(row["rejects_affine_covariance_at_family_level"], not interval[0] <= 0 <= interval[1])
        residual_summary[model] = {"estimated_contrast": contrast, "truth": truth, "interval": interval,
                                   "covers_truth": row["contains_true_residual"],
                                   "rejects_affine_covariance": row["rejects_affine_covariance_at_family_level"]}
        c, b, a = polynomials[model]
        w = optima[model]
        optimum = c + b * b / (4 * a)
        wrong = optima["switching" if model == "simultaneous" else "simultaneous"]
        loss = a * (w - wrong) ** 2
        row = result["constant_control_optimization"][model]
        equal(row["optimal_weight_fraction"], str(w))
        equal(row["optimal_certainty_equivalent_fraction"], str(optimum))
        close(row["optimal_weight"], w)
        close(row["optimal_certainty_equivalent"], optimum)
        close(row["loss_from_wrong_clock_model"], loss)
        close(row["actual_value_at_other_model_weight"], optimum - loss)
        nearest = round(w * 20000)
        close(row["grid_best_weight"], Q(nearest, 20000))
        close(row["grid_value_gap"], a * (Q(nearest, 20000) - w) ** 2)
        close(row["analytic_grid_gap_upper_bound"], a / (40000 ** 2))
        optimum_summary[model] = {"weight_fraction": str(w), "value_fraction": str(optimum),
                                  "wrong_clock_loss_fraction": str(loss), "wrong_clock_loss": float(loss)}

    # Explicit rational 2-by-2 covariance calculation, independent of NumPy einsum/eigh.
    factors = [[[Q(str(v)) for v in row] for row in factor] for factor in
               [[[1.0, 0.2], [0.1, 0.5]], [[-0.8, 0.0], [0.2, 0.3]], [[0.3, -0.2], [-0.1, 0.9]]]]
    weights = [Q(1, 5), Q(1, 2), Q(3, 10)]
    mean = [[sum(weights[m] * factors[m][i][k] for m in range(3)) for k in range(2)] for i in range(2)]
    difference = [[sum(weights[m] * sum(factors[m][i][k] * factors[m][j][k] for k in range(2)) for m in range(3))
                   - sum(mean[i][k] * mean[j][k] for k in range(2)) for j in range(2)] for i in range(2)]
    centered = [[sum(weights[m] * sum((factors[m][i][k] - mean[i][k]) * (factors[m][j][k] - mean[j][k]) for k in range(2)) for m in range(3)) for j in range(2)] for i in range(2)]
    equal(difference, centered)
    determinant = difference[0][0] * difference[1][1] - difference[0][1] ** 2
    assert difference[0][0] >= 0 and difference[1][1] >= 0 and determinant >= 0
    trace = difference[0][0] + difference[1][1]
    spread = math.sqrt(float((difference[0][0] - difference[1][1]) ** 2 + 4 * difference[0][1] ** 2))
    eigenvalues = [(float(trace) - spread) / 2, (float(trace) + spread) / 2]
    for actual, expected in zip(result["matrix_identity"]["eigenvalues"], eigenvalues):
        close(actual, expected)
    close(result["matrix_identity"]["max_absolute_error"], 0)
    expected_checks = {
        "matrix_covariance_identity": True,
        "matrix_covariance_difference_psd": True,
        "fraction_optima_match_float": True,
        "dense_grid_within_analytic_bound": True,
        "realized_joint_intervals_cover_analytic_residuals": all(
            row["covers_truth"] for row in residual_summary.values()
        ),
        "simultaneous_rejects_affine_null": residual_summary["simultaneous"]["rejects_affine_covariance"],
        "switching_does_not_reject_affine_null": not residual_summary["switching"]["rejects_affine_covariance"],
    }
    equal(result["checks"], expected_checks)
    equal(result["all_realized_checks_pass"], all(result["checks"].values()))
    equal(status["statistical_checks_pass"], result["all_realized_checks_pass"])
    return {"schema": "hepta.common-clock-independent-verification.v1", "attempt": 2,
            "method": "stdlib_exact_fraction_polynomial_optima_explicit_matrix_and_interval_recalculation_no_resampling",
            "numerical_or_exact_comparisons": comparisons, "integrity_verified": True,
            "reported_values_consistent": True, "archive_sha256": hashlib.sha256(archive_bytes).hexdigest(),
            "source_sha256": source_sha, "protocol_sha256": protocol_sha,
            "result_sha256": hashlib.sha256((root / "results.json").read_bytes()).hexdigest(),
            "all_realized_checks_pass": result["all_realized_checks_pass"],
            "all_six_variance_intervals_cover_truth": all(all(v) for v in interval_truth_coverage.values()),
            "residuals": residual_summary, "constant_control_optimization": optimum_summary,
            "covariance_difference_exact": [[str(v) for v in row] for row in difference],
            "covariance_difference_determinant_exact": str(determinant),
            "scope": result["scope"], "model_training_performed": False, "natural_media_calibration": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = verify(args.directory, args.archive)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report, indent=2, allow_nan=False))
