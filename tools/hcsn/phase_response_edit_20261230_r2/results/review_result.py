"""Read back published periodic-edit data; no ODE solve or parameter update."""
import hashlib
import json
from pathlib import Path
import platform
import uuid

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
ORBIT = HERE.parent.parent / "phase_orbit_20261230_r2" / "results"
EXPECTED_SOURCE = {
    "tools/hcsn/phase_network_20261230/model.py": "942d2365f16b9e818a661e46145481821ae840d2f258c82532239353abfab711",
    "tools/hcsn/phase_network_20261230/feature_chart.py": "045465e951a6630b30b488ac4b47b871445e2bb2caebf95d5daff814bc9c710e",
    "tools/hcsn/phase_network_20261230/PERIODIC_TRAINING.json": "393f61fd500e3213c4aadc4615cbaaa2c5e74157e16661bbe28cd91f3df9b93a",
    "tools/hcsn/feature_gauge_20261230/gauge.py": "d17a6e4ae20c6322c7ca06a5df54145074c0aeb6ee1ed9368cfded6002463e8d",
    "tools/hcsn/parameter_gauge_20261230/gauge.py": "8a0a4eb883512be0ac2c8809c186a1bd2b9d69bf8828cc99de55f51dfa0f76bb",
    "tools/hcsn/parameter_flow_20261230/model.py": "dad471364eb3a943b049916d43cc630b2933b9cc2f72ff62cb12c20244dd10f4",
    "tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py": "1a7fb9480bca8fd127241b2488834bc682626f817469f8a69e07097f74adf4b6",
    "tools/hcsn/phase_orbit_20261230_r2/model.py": "e2fec176c85bc61273a80468391496cb26682504f570c1927fc6511737c53b64",
    "tools/hcsn/phase_orbit_20261230_r2/qualify.py": "b393fa725d9105c7e993ea5b57758046c05119c8edccc11ae7627bfdef138163",
    "tools/hcsn/phase_orbit_20261230_r2/PROTOCOL_ZH.md": "3c08b9a0434247afac8c045f38d0c2d1b0473b4ef26962cad9c93c64b18da7a3",
    "tools/hcsn/phase_orbit_20261230_r2/REFINEMENT_ADDENDUM_ZH.md": "a620e871fded0d4302cc3392ca0026c8d62a4c90d8be48a20bb5737108d151e2",
    "tools/hcsn/phase_response_edit_20261230_r2/model.py": "1c7c5c7adfd0abd359880570e68ccc6fa7e5c5c40af6818f670c502471d30780",
    "tools/hcsn/phase_response_edit_20261230_r2/qualify.py": "734ca06e4b7087dc0104f2354baad991faa565c889c14070b8b31628e308da4b",
    "tools/hcsn/phase_response_edit_20261230_r2/PROTOCOL_ZH.md": "e8370e8aa7b10100c3a95c75d0322783e49409d4156aa0dece777b59bf469579",
    "tools/hcsn/phase_response_edit_20261230_r2/THEOREM_ZH.md": "f111e4f88d282ae1dbb656d4401588bcbe399e86e86f958da5b0359596e8486f",
    "tools/hcsn/phase_response_edit_20261230_r2/PREREQUISITE_ADDENDUM_ZH.md": "9c46b1d5bc76d25976187ac16ffc062497dfbbbeabf0df47c06b1010c6b2d04e"
}
SOURCE_COMMIT = "ff769c3f8f50362487635961b3c8e483a363a52f"
RESULT_COMMIT = "b6dd9d021e197ae854444497afbe08d024fb12f7"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def arr(value):
    return np.asarray(value, dtype=float)


def maximum(value):
    return float(np.max(np.abs(value)))


def relative(a, b):
    a, b = arr(a), arr(b)
    return float(np.linalg.norm(a - b) /
                 max(np.linalg.norm(a), np.linalg.norm(b), 1e-14))


def main():
    result = json.loads((HERE / "RESULTS.json").read_text())
    wrapper = json.loads((HERE / "CLOUD_WRAPPER.json").read_text())
    lower = json.loads((ORBIT / "LOWER_RESULTS.json").read_text())
    upper = json.loads((ORBIT / "UPPER_RESULTS.json").read_text())
    base = result["base_orbit"]
    states = arr(result["baseline_states"])
    scales = arr(result["coordinate_scales"])
    c = arr(result["target_row"])
    projected = c.copy()
    projected[:7] = 0
    constraints = np.vstack((c, np.c_[np.eye(7), np.zeros((7, 7))]))
    expected_c = arr(lower["base_samples"]["phase_jacobian"])[0, 2] * scales / .1
    checks = {
        "declared_success_and_fixed_source": result["acceptance"] is True
            and result["source_commit"] == SOURCE_COMMIT
            and all(v is True for v in result["checks"].values()),
        "sixteen_source_files_match_frozen_bytes": result["source_sha256"] == EXPECTED_SOURCE
            and all(sha(ROOT / p) == h for p, h in EXPECTED_SOURCE.items()),
        "wrapper_runtime_sources_match": all(wrapper["source_sha256"].get(p) == h
            for p, h in EXPECTED_SOURCE.items()) and wrapper["scientific_returncode"] == 0,
        "prerequisite_raw_bytes_match": all(
            sha(ORBIT / (p["profile"].upper() + "_RESULTS.json")) == p["sha256"]
            and p["sha256"] == wrapper["source_sha256"]["inputs/" + p["profile"].upper() + "_RESULTS.json"]
            for p in result["prerequisites"]),
        "prerequisites_are_distinct_complete_executions": lower["acceptance"] is True
            and upper["acceptance"] is True and lower["execution_id"] != upper["execution_id"]
            and [p["execution_id"] for p in result["prerequisites"]]
                == [lower["execution_id"], upper["execution_id"]],
        "baseline_agrees_with_both_prior_qualifications": all(
            maximum(arr(prior["base_orbit"]["unknown"]) - arr(base["unknown"])) == 0
            and maximum(arr(prior["base_samples"]["states"]) - states) < 1e-12
            for prior in (lower, upper)),
        "target_row_reproduced_from_prior_full_periodic_jacobian":
            maximum(c - expected_c) < 1e-13,
    }
    rows = []
    for candidate in result["candidates"]:
        change = arr(candidate["linear_edit"]["scaled_change"])
        d = candidate["increment"] / .1
        desired = np.r_[d, np.zeros(7)]
        # An independent Gram-system solve, not the editor's explicit projection or SVD.
        gram_change = constraints.T @ np.linalg.solve(constraints @ constraints.T, desired)
        exact_projection = projected * d / np.dot(projected, projected)
        delta = arr(candidate["states"]) - states
        residual = float(delta[0, 2] - candidate["increment"])
        period_change = float(candidate["orbit"]["period"] - base["period"])
        row = {
            "increment": candidate["increment"],
            "scaled_change_norm": float(np.linalg.norm(change)),
            "gram_solution_relative_difference": relative(change, gram_change),
            "projection_max_abs_difference": maximum(change - exact_projection),
            "recorded_svd_relative_difference": relative(change,
                candidate["linear_edit"]["independent_svd_change"]),
            "linear_constraint_max_abs": maximum(constraints @ change - desired),
            "eta_reconstruction_max_abs": maximum(arr(candidate["eta"])
                - arr(base["eta"]) - (scales * change).reshape(2, 7)),
            "stored_phase_change_max_abs_difference": maximum(delta
                - arr(candidate["all_phase_state_changes"])),
            "target_residual": residual,
            "target_residual_difference": abs(residual - candidate["raw_target_residual"]),
            "relative_target_error": abs(residual) / candidate["increment"],
            "lower_phase_max_abs_change": maximum(delta[:, :2]),
            "upper_phase_changes": delta[:, 2:].tolist(),
            "period_change": period_change,
            "same_baseline_seed": candidate["seed"] == base["unknown"]
                and candidate["orbit"]["trace"][0]["unknown"] == base["unknown"],
        }
        row["checks"] = {
            "minimum_norm_linear_solution": row["gram_solution_relative_difference"] < 5e-12
                and row["projection_max_abs_difference"] < 1e-15
                and row["recorded_svd_relative_difference"] < 5e-12
                and row["linear_constraint_max_abs"] < 1e-12,
            "parameters_and_seed": row["eta_reconstruction_max_abs"] < 1e-14
                and np.array_equal(change[:7], np.zeros(7)) and row["same_baseline_seed"],
            "phase_and_residual_arithmetic": row["stored_phase_change_max_abs_difference"] == 0
                and row["target_residual_difference"] == 0
                and row["lower_phase_max_abs_change"] == candidate["lower_phase_max_abs_change"]
                and period_change == candidate["period_change"],
            "predeclared_nonlinear_target_and_protection": abs(residual) <= .15 * candidate["increment"]
                and row["lower_phase_max_abs_change"] <= 5e-8 and abs(period_change) <= 5e-8,
            "root_and_continuation": candidate["orbit"]["residual_max_abs"] <= 2e-10
                and candidate["orbit"]["singular_values"][-1] > 1e-5
                and candidate["orbit"]["phase_crossing"] > .02
                and min(candidate["guaranteed_lower_bounds"]) > 0
                and candidate["minimum_sampled_log_distance"] > 0,
        }
        rows.append(row)
    negative = result["negative_control"]
    negative_change = arr(negative["linear_edit"]["scaled_change"])
    negative_expected = c * (negative["increment"] / .1) / np.dot(c, c)
    negative_delta = arr(negative["states"]) - states
    negative_summary = {
        "projection_difference": maximum(negative_change - negative_expected),
        "scaled_change_norm": float(np.linalg.norm(negative_change)),
        "lower_parameter_change_norm": float(np.linalg.norm(negative_change[:7])),
        "target_residual": float(negative_delta[0, 2] - negative["increment"]),
        "lower_phase_max_abs_change": maximum(negative_delta[:, :2]),
        "period_change": float(negative["orbit"]["period"] - base["period"]),
        "all_phase_state_changes": negative_delta.tolist(),
    }
    ratios = [abs(rows[i+1]["target_residual"] / rows[i]["target_residual"]) for i in (0, 1)]
    checks.update(
        all_candidate_arithmetic_and_gates=all(all(row["checks"].values()) for row in rows),
        unprotected_control_arithmetic=negative_summary["projection_difference"] < 1e-15
            and maximum(negative_delta - arr(negative["all_phase_state_changes"])) == 0
            and negative_summary["target_residual"] == negative["raw_target_residual"]
            and negative_summary["lower_phase_max_abs_change"] == negative["lower_phase_max_abs_change"]
            and negative_summary["period_change"] == negative["period_change"],
        unprotected_tradeoff_retained=negative_summary["scaled_change_norm"] < rows[0]["scaled_change_norm"]
            and abs(negative_summary["target_residual"]) < abs(rows[0]["target_residual"])
            and negative_summary["lower_phase_max_abs_change"] > 5e-8
            and abs(negative_summary["period_change"]) > 5e-8,
        halving_arithmetic=all(abs(ratios[i] - result["residual_scaling"][i]["ratio_if_larger_nonzero"]) < 1e-14
            and abs(rows[i+1]["target_residual"]) <= .4 * abs(rows[i]["target_residual"]) + 5e-9
            for i in (0, 1)),
        integration_accounting=len(result["integrations"]) == result["integration_count"] == 28
            and all(row["success"] is True and row["nfev"] is not None for row in result["integrations"])
            and sum(row["nfev"] for row in result["integrations"]) == result["rhs_calls_total"],
    )
    report = {
        "schema": "hepta.hcsn.phase-response-author-arithmetic-review.v1",
        "execution_id": str(uuid.uuid4()), "reviewer_role": "source author arithmetic readback",
        "result_commit": RESULT_COMMIT, "result_execution_id": result["execution_id"],
        "new_ode_integrations": 0, "reviewer_sha256": sha(Path(__file__)),
        "input_sha256": {p.name: sha(p) for p in
            (HERE / "RESULTS.json", HERE / "CLOUD_WRAPPER.json",
             ORBIT / "LOWER_RESULTS.json", ORBIT / "UPPER_RESULTS.json")},
        "versions": {"python": platform.python_version(), "numpy": np.__version__},
        "checks": checks, "acceptance": all(checks.values()),
        "target_row_reconstruction_max_abs": maximum(c - expected_c),
        "candidate_arithmetic": rows, "negative_control_arithmetic": negative_summary,
        "halving_error_ratios": ratios,
        "cost": {"integrations": result["integration_count"], "rhs_calls": result["rhs_calls_total"],
            "point_flows": result["point_flow_calls"], "scientific_seconds": result["elapsed_seconds"],
            "wrapper_seconds": wrapper["elapsed_seconds"]},
        "qualifications": [
            "This reuses stored floating-point trajectories; it does not independently solve the ODE or prove its numerical error.",
            "Protected lower parameters imply local structural preservation only on the theorem's admitted periodic branch.",
            "Upper phase changes outside the target are recorded, not constrained.",
            "Three independent increments share one baseline; they are not three successive training steps.",
            "The editor uses analytic derivatives and periodic Newton solves; it is neither derivative-free nor semantic knowledge writing.",
        ],
    }
    (HERE / "RESULT_REVIEW.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report, allow_nan=False))
    return 0 if report["acceptance"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
