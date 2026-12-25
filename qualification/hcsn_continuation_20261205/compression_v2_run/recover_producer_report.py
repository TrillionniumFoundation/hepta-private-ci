"""Recover reporting from the sole saved producer array; never rerun its SVD."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform

import numpy as np
import scipy


HERE = Path(__file__).resolve().parent
EXPECTED = "4c7f085704dcf7739a7fa673298dc907e9ba3e8156398b782662b8f975165d9c"


def main():
    output = HERE / "RECOVERED_PRODUCER_REPORT.json"
    if output.exists():
        raise FileExistsError("Recovery output already exists")
    source = HERE / "producer/arrays.npz"
    observed = hashlib.sha256(source.read_bytes()).hexdigest()
    if observed != EXPECTED:
        raise ArithmeticError("The original producer array changed")
    with np.load(source, allow_pickle=False) as data:
        a = {key: data[key].copy() for key in data.files}
    with np.load(HERE / "normalized_flux/arrays.npz", allow_pickle=False) as data:
        ref = {key: data["fine_" + key].copy() for key in ("log_weights", "slopes", "features")}
    eta = a["eta"]
    selected = np.flatnonzero(eta > 0)
    checks = {
        "same_original_table": all(np.array_equal(a["original_" + k], v) for k, v in ref.items()),
        "positive_finite_history": bool(np.all(np.isfinite(a["eta_history"])) and np.all(a["eta_history"] >= 0)),
        "initial_all_ones": bool(np.array_equal(a["eta_history"][0], np.ones(256))),
        "final_history_matches": bool(np.array_equal(a["eta_history"][-1], eta)),
        "expected_history_shapes": a["eta_history"].shape == (203, 256) and a["subset_history"].shape == (202, 55),
        "exact202_eliminations": len(a["pivot_history"]) == 202,
        "at_most54_active_atoms": len(selected) <= 54,
        "at_least_one_active_atom": len(selected) > 0,
        "retained_indices_match": bool(np.array_equal(a["selected_original_indices"], np.r_[0, selected + 1])),
        "finite_compressed_table": all(np.isfinite(a["compressed_" + k]).all() for k in ref),
        "refractory_atom_preserved": all(np.array_equal(a["compressed_" + k][0], v[0]) for k, v in ref.items()),
        "retained_slopes_preserved": bool(np.array_equal(a["compressed_slopes"][1:], ref["slopes"][selected + 1])),
        "retained_features_preserved": bool(np.array_equal(a["compressed_features"][1:], ref["features"][selected + 1])),
    }
    step_checks = []
    for i, indices in enumerate(a["subset_history"]):
        prior, following = a["eta_history"][i:i + 2]
        pivot = int(a["pivot_history"][i])
        positions = np.flatnonzero(indices == pivot)
        if len(positions) != 1:
            step_checks.append(False)
            continue
        local_pivot = int(positions[0])
        proposal = prior[indices] - a["step_history"][i] * a["direction_history"][i]
        residue_matches = proposal[local_pivot] == a["removed_roundoff_mass"][i]
        proposal[local_pivot] = 0
        replay = prior.copy()
        replay[indices] = proposal
        step_checks.append(bool(residue_matches and np.array_equal(replay, following)
                                and np.array_equal(indices, np.flatnonzero(prior > 0)[:55])
                                and np.count_nonzero(following > 0) < np.count_nonzero(prior > 0)))
    checks["all202_logged_updates_replay_exactly"] = all(step_checks)
    metrics = {
        "total_atoms": len(a["compressed_slopes"]),
        "active_atoms": len(selected),
        "elimination_steps": len(a["pivot_history"]),
        "eta_maximum": float(eta.max()),
        "maximum_null_direction_residual": float(np.max(np.abs(a["null_residual_history"]))),
        "moment_maximum_absolute_residual": float(np.max(np.abs(a["moment_residual_history"]))),
        "unit_row_normalization_error": float(np.max(np.abs(a["moment_baseline"] - 1))),
        "maximum_removed_roundoff_weight": float(np.max(a["removed_roundoff_mass"])),
        "sum_removed_roundoff_weights": float(np.sum(a["removed_roundoff_mass"])),
        "float_node_maximum_value_difference": float(np.max(np.abs(a["original_diagnostic_value"] - a["compressed_diagnostic_value"]))),
        "float_node_maximum_derivative_difference": float(np.max(np.abs(a["original_diagnostic_derivative"] - a["compressed_diagnostic_derivative"]))),
    }
    timing = []
    for batch in (1, 4096):
        times = a[f"batch{batch}_times_original_compressed"]
        ratios = times[:, 0] / times[:, 1]
        checks[f"batch{batch}_original_timing_complete"] = bool(times.shape == (20, 2) and np.all(np.isfinite(times)) and np.all(times > 0))
        timing.append({"batch": batch, "original_observations": 20,
                       "median_seconds_original_compressed": np.median(times, axis=0).tolist(),
                       "paired_original_over_compressed_median": float(np.median(ratios)),
                       "paired_ratio_range": [float(ratios.min()), float(ratios.max())],
                       "source": "raw array from the sole original producer; not retimed"})
    report = {
        "recovered_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_arrays_sha256": observed,
        "recovery_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "producer_status": "exit 1 after saving complete arrays; report construction failed",
        "failure": "compress.py line 190: abs(null_residuals) received a Python list",
        "producer_rerun": False, "new_candidates": 0,
        "source_unchanged": True, "source_commit": "359b2a2a6b4780c0892a60f4ae981833722ba480",
        "environment": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__},
        "checks": checks, "all_recovery_checks_pass": all(checks.values()),
        "metrics": metrics, "timing": timing,
        "lost_unsaved_fields": ["reduction_seconds", "producer_main_seconds_before_results_json", "caught_warning_records"],
        "available_whole_process_timing": "producer_END.json includes imports, process startup and failed report construction",
        "interval_acceptance": "pending the unchanged independent verifier; recovery checks do not establish uniform errors",
    }
    with output.open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"all_recovery_checks_pass": report["all_recovery_checks_pass"], "metrics": metrics, "timing": timing}), flush=True)
    if not report["all_recovery_checks_pass"]:
        raise ArithmeticError("Saved history failed independent structural recovery")


if __name__ == "__main__":
    main()
