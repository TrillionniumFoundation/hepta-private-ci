"""Check retained CE records and arrays without importing or rerunning science."""
from __future__ import annotations

from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import zipfile

import numpy as np


def verify(root: Path, archive_path: Path) -> dict:
    sha = lambda raw: hashlib.sha256(raw).hexdigest()
    archive_bytes = archive_path.read_bytes()
    delivery = json.loads((root / "DELIVERY.json").read_bytes())
    assert sha(archive_bytes) == delivery["archive_sha256"]
    assert len(archive_bytes) == delivery["archive_bytes"]
    with zipfile.ZipFile(archive_path) as archive:
        assert archive.testzip() is None
        manifest = json.loads(archive.read("ARTIFACT_MANIFEST.json"))
        assert set(archive.namelist()) == set(manifest["files"]) | {"ARTIFACT_MANIFEST.json"}
        for name, info in manifest["files"].items():
            raw = archive.read(name)
            assert sha(raw) == info["sha256"] and len(raw) == info["bytes"]
            assert raw == (root / name).read_bytes()
    science = root / "science"
    output = science / "results_v3"
    protocol = json.loads((science / "PROTOCOL.json").read_bytes())
    assert sha((science / "PROTOCOL.json").read_bytes()) == "56479ef9049f54df64e61c8b7321113b59284fec291b47d2df9a957132bbb693"
    for name, expected in protocol["source_sha256"].items():
        assert sha((science / name).read_bytes()) == expected
    status = json.loads((root / "RUN_STATUS.json").read_bytes())
    result = json.loads((output / "RESULT.json").read_bytes())
    start = json.loads((output / "START.json").read_bytes())
    fits = json.loads((output / "PRODUCTION_FITS.json").read_bytes())
    assert sha((output / "RESULT.json").read_bytes()) == status["result_sha256"]
    assert sha((output / "GRID.npz").read_bytes()) == result["grid_sha256"]
    assert status["scientific_dispatches"] == 1 and status["scientific_retries"] == 0
    assert status["scientific_complete"] and status["child_exit_code"] == 0
    assert status["source_commit"] == "03c0f01d6ebd195be1efaf845d5ac9868e4b8a35"
    assert status["result_source_bound"] and all(status["frozen_files_unchanged"].values())
    assert start["source_hash_matches"] == {name: True for name in protocol["source_sha256"]}
    limits = json.loads((root / "CHILD_LIMITS.json").read_bytes())
    assert limits["cpu_seconds"] == [60, 60]
    assert limits["address_space_bytes"] == [536870912, 536870912]
    assert len(limits["cpu_affinity"]) == 1
    environment = json.loads((root / "ENVIRONMENT_BEFORE_FITTING.json").read_bytes())
    assert environment["actual"] == status["result_environment"]
    keys = [p["key"] for p in protocol["fixed_profiles_in_order"]]
    assert keys == [r["key"] for r in result["profiles"]] == [f["key"] for f in fits]
    grid = np.load(output / "GRID.npz", allow_pickle=False)
    expected_array_names = {"eta", "true_ce"}
    for key in keys:
        expected_array_names.update(key + suffix for suffix in ("_scores", "_choices_budget2", "_regrets_budget2", "_absolute_errors"))
    assert set(grid.files) == expected_array_names
    eta = grid["eta"]
    truths = grid["true_ce"]
    assert eta.shape == (4097,) and truths.shape == (4097, 2)
    assert np.array_equal(eta, np.arange(4097) / 2048)
    assert np.all(truths[:, 0] == 0.5)
    assert np.array_equal(truths[0], [0.5, 0.75])
    old_fits = {r["key"]: r for r in json.loads((science / "BASELINE_FITS_V2.json").read_bytes())}
    moments = json.loads((output / "MOMENTS.json").read_bytes())
    assert moments["exact_means"] == ["1/2", "3/4"]
    assert moments["exact_variances"] == ["0", "49/16"]
    summaries = []
    trace_count = 0
    scalar_grid_values_checked = 0
    for fit, evaluation in zip(fits, result["profiles"]):
        key = fit["key"]
        assert fit == json.loads((output / (key + "_FIT.json")).read_bytes())
        assert evaluation == json.loads((output / (key + "_EVALUATION.json")).read_bytes())
        assert fit["status"] == evaluation["status"] == "fit_completed"
        trace = [json.loads(line) for line in (output / (key + "_TRACE.jsonl")).read_text().splitlines()]
        trace_count += len(trace)
        iterates = [r for r in trace if r["type"] == "iterate"]
        directions = [r for r in trace if r["type"] == "direction"]
        trials = [r for r in trace if r["type"] == "trial"]
        accepted = [r for r in trials if r["accepted"]]
        assert len(directions) == fit["solver"]["linear_solves"]
        assert len(accepted) == fit["solver"]["updates"]
        assert len(iterates) == len(accepted) + 1
        assert iterates[-1]["coefficients"] == fit["free_coefficients"]
        assert [r["iteration"] for r in iterates] == list(range(len(iterates)))
        assert all(r["original_prediction_domain_ok"] for r in iterates + accepted)
        assert all(r["objective"] <= r["armijo_ceiling"] + r["numerical_allowance"] for r in accepted)
        assert iterates[-1]["gradient_norm"] == fit["solver"]["gradient_norm"]
        assert fit["full_coefficients"][0] == 0.5 and fit["full_coefficients"][4] == 0.75
        if fit["arm"] == "mean":
            assert fit["fixed_coefficient_ridge_constant"] == 13 * fit["ridge"] / 32
            assert fit["free_dimension"] == 6
            assert fit["free_coefficient_indices"] == [1, 2, 3, 5, 6, 7]
            assert fit["full_coefficients"] == old_fits[key.replace("mean_", "anchored_")]["full_coefficients"]
        else:
            assert fit["arm"] == "moment"
            assert fit["free_dimension"] == 4
            assert fit["free_coefficient_indices"] == [2, 3, 6, 7]
            assert fit["fixed_coefficient_ridge_constant"] == 2609 * fit["ridge"] / 512
            assert fit["full_coefficients"][1] == 0 and fit["full_coefficients"][5] == -49/16
            assert fit["fixed_coefficients"] == [0.5, 0, 0, 0, 0.75, -49/16, 0, 0]
        assert fit["original_full_ridge_objective"] == fit["centered_objective"] + fit["fixed_coefficient_ridge_constant"]
        reference = evaluation["reference"]
        with localcontext() as ctx:
            ctx.prec = 100
            g = [Decimal(x) for x in reference["all_eight_gradient_coordinates"]]
            norm = sum(g[i] ** 2 for i in reference["stationarity_indices"]).sqrt()
            assert abs(norm - Decimal(reference["free_gradient_norm"])) <= Decimal("1e-70")
            assert reference["gradient_gate_passed"] == (norm <= Decimal("2.1e-12"))
            value = Decimal(reference["original_objective"])
            reported_value = Decimal.from_float(fit["original_full_ridge_objective"])
            assert reference["objective_agreement_passed"] == (abs(value - reported_value) <= Decimal("2e-12") * (1 + abs(value)))
            assert reference["reference_gradient_absolute_error_bound"] is None
            assert reference["is_formal_interval_reference"] is False
        scores = grid[key + "_scores"]
        choices = grid[key + "_choices_budget2"]
        regrets = grid[key + "_regrets_budget2"]
        errors = grid[key + "_absolute_errors"]
        assert scores.shape == errors.shape == (4097, 2)
        assert choices.shape == regrets.shape == (4097,)
        assert all(np.isfinite(a).all() for a in (scores, regrets, errors))
        assert np.array_equal(choices, (scores[:, 1] > scores[:, 0]).astype(np.int8))
        assert np.all(regrets >= 0)
        assert np.allclose(regrets, truths.max(axis=1) - truths[np.arange(4097), choices], rtol=0, atol=5e-15)
        assert np.allclose(errors, np.abs(scores - truths), rtol=0, atol=5e-15)
        scalar_grid_values_checked += scores.size + choices.size + regrets.size + errors.size
        policy = evaluation["policy"]
        for field, indices in (("original_grid", np.arange(0, 4097, 128)), ("fixed_dense_grid", np.arange(4097))):
            p = policy[field]
            assert p["point_count"] == len(indices)
            assert p["maximum_actual_regret_budget2"] == float(regrets[indices].max())
            assert p["wrong_choice_count_budget2"] == int(np.count_nonzero(regrets[indices] > 0))
            assert p["maximum_prediction_error"] == errors[indices].max(axis=0).tolist()
            assert p["actual_regret_budget1"] == 0
        assert policy["eta_zero"] == {"scores": scores[0].tolist(), "chosen_action_budget2": int(choices[0]), "regret_budget2": float(regrets[0]),
                                      "derivatives_in_eta": [fit["full_coefficients"][1]/2, fit["full_coefficients"][5]/2]}
        assert policy["mean_anchor_exact_at_zero"] is True
        if fit["arm"] == "moment":
            assert policy["variance_slope_anchor_preserved"] is True
            assert policy["eta_zero"]["derivatives_in_eta"] == [0, -49/32]
        else:
            assert policy["variance_slope_anchor_preserved"] is None
        max_idx = int(np.argmax(regrets))
        wrong = np.flatnonzero(regrets > 0)
        summaries.append({"key": key, "dense_max_regret": float(regrets[max_idx]),
                          "dense_argmax_eta": float(eta[max_idx]), "dense_wrong_choices": int(len(wrong)),
                          "wrong_choice_eta_range": [float(eta[wrong[0]]), float(eta[wrong[-1]])] if len(wrong) else None,
                          "original_grid_max_regret": policy["original_grid"]["maximum_actual_regret_budget2"],
                          "zero_risk_regret": float(regrets[0]),
                          "linear_solves": fit["solver"]["linear_solves"], "updates": fit["solver"]["updates"],
                          "full_objective": fit["original_full_ridge_objective"],
                          "free_gradient_norm_reference": reference["free_gradient_norm"],
                          "formal_gradient_error_bound_available": False})
    by_key = {fit["key"]: fit for fit in fits}
    for comparison, suffix in zip(result["objective_comparisons"], ("r64", "r256")):
        delta = by_key["moment_" + suffix]["original_full_ridge_objective"] - by_key["mean_" + suffix]["original_full_ridge_objective"]
        assert comparison["moment_minus_mean_original_objective"] == delta
    assert result["all_predeclared_profiles_attempted"] and result["all_numerical_validation_passed"]
    return {"schema": "hepta.ce-moment-anchor-artifact-verification.v1",
            "method": "retained_array_trace_and_decimal_record_consistency_no_science_import_no_refit_no_sampling",
            "archive_sha256": sha(archive_bytes), "archive_bytes": len(archive_bytes),
            "archive_members": len(manifest["files"]) + 1, "source_files_including_protocol": 10,
            "crc_manifest_and_frozen_source_verified": True,
            "scalar_grid_values_checked": scalar_grid_values_checked,
            "trace_records_checked": trace_count, "all_profiles_preserved": True,
            "mean_control_coefficients_equal_v2_exactly": True,
            "complete_positive_regret_curves_preserved": True,
            "same_python_numpy_mpmath_versions_as_v2": environment["same_package_versions_as_v2"],
            "same_versions_are_not_complete_binary_identity": True,
            "profiles": summaries, "objective_comparisons": result["objective_comparisons"],
            "scientific_scope": "four_frozen_convex_critic_fits_on_known_complete_terminal_laws",
            "natural_media_calibration": False, "sample_training": False,
            "rigorous_reference_gradient_error_bound": None,
            "all_risk_optimal_policy_certified": False}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = verify(args.directory, args.archive)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report, indent=2, allow_nan=False))
