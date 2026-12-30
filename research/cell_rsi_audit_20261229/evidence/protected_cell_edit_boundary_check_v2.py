"""Deterministic local algebra cases; no real model, HIA, or RSI execution."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import platform

import numpy as np


def run(version):
    here = Path(__file__).resolve().parent
    name = "protected_cell_edit_experiment_v1.py" if version == "v1" else "protected_cell_edit_experiment.py"
    source = here / name
    before = source.read_bytes()
    historical = here / "protected_cell_edit_results.json"
    historical_before = historical.read_bytes()
    spec = importlib.util.spec_from_file_location("protected_edit_boundary_target", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    # The expected updates and final residuals are hand-specified exact binary
    # values, rather than recomputing the implementation's update formula.
    cases = [
        ("zero_residual_zero_projection", [[2., 3.]], [1., 0.], [2.],
         "already_satisfied", [[0., 0.]], [0., 0.], [0.]),
        ("zero_residual_nonzero_projection", [[2., 3.]], [0., 1.], [3.],
         "already_satisfied", [[0., 0.]], [0., 1.], [0.]),
        ("nonzero_residual_zero_projection", [[2., 3.]], [1., 0.], [4.],
         "blocked_by_protected_span", [[0., 0.]], [0., 0.], [2.]),
        ("ordinary_editable", [[2., 3.]], [1., 1.], [7.],
         "edited", [[0., 1.]], [0., 1.], [1.]),
        ("tiny_nonzero_residual_is_not_zero", [[0., 0.]], [0., 1.], [2.**-40],
         "edited", [[0., 2.**-41]], [0., 1.], [2.**-41]),
    ]
    records = []
    for label, raw_weight, raw_x, raw_target, expected_state, expected_delta, expected_z, expected_after in cases:
        weight, x, target = [np.array(value, dtype=np.float64)
                             for value in (raw_weight, raw_x, raw_target)]
        basis = np.array([[1.], [0.]], dtype=np.float64)
        original_weight = weight.copy()
        delta, z, state = module.projected_edit(weight, x, target, basis, 1.)
        residual_before = target - weight @ x
        residual_after = target - (weight + delta) @ x
        counted_as_edit = state == "edited"
        checks = {
            "state": state == expected_state,
            "exact_update": bool(np.array_equal(delta, np.array(expected_delta))),
            "exact_projection": bool(np.array_equal(z, np.array(expected_z))),
            "exact_final_residual": bool(np.array_equal(residual_after, np.array(expected_after))),
            "protected_span_unchanged": bool(np.count_nonzero(delta @ basis) == 0),
            "input_weight_unchanged": bool(np.array_equal(weight, original_weight)),
            "only_nonzero_edits_counted": counted_as_edit == (expected_state == "edited"),
        }
        if expected_state == "already_satisfied":
            checks["already_satisfied_has_no_new_gain"] = bool(
                not counted_as_edit and np.count_nonzero(delta) == 0
                and np.count_nonzero(residual_before) == 0
                and np.count_nonzero(residual_after) == 0)
        records.append({
            "case": label, "weight": raw_weight, "x": raw_x,
            "target": raw_target, "basis": basis.tolist(), "eta": 1.,
            "expected_state": expected_state, "actual_state": state,
            "expected_delta": expected_delta, "actual_delta": delta.tolist(),
            "projected_input": z.tolist(),
            "residual_before": residual_before.tolist(),
            "residual_after": residual_after.tolist(),
            "counted_as_edit": counted_as_edit,
            "residual_norm_decrease": float(np.linalg.norm(residual_before) - np.linalg.norm(residual_after)),
            "checks": checks, "passed": all(checks.values()),
        })
    source_unchanged = source.read_bytes() == before
    history_unchanged = historical.read_bytes() == historical_before
    report = {
        "schema": "hepta.protected-cell-edit.deterministic-boundary.v2",
        "target_version": version, "target_source": name,
        "target_source_sha256": hashlib.sha256(before).hexdigest(),
        "boundary_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "historical_result_sha256": hashlib.sha256(historical_before).hexdigest(),
        "source_unchanged_during_run": source_unchanged,
        "historical_result_unchanged_during_run": history_unchanged,
        "python": platform.python_version(), "numpy": np.__version__,
        "case_count": len(records), "passed_cases": sum(row["passed"] for row in records),
        "failed_cases": [row["case"] for row in records if not row["passed"]],
        "passed": all(row["passed"] for row in records) and source_unchanged and history_unchanged,
        "local_algebra_calls": len(records), "random_grid_runs": 0,
        "real_model_calls": 0, "hia_calls": 0,
        "scope": "Five exact local linear-algebra cases, including four status combinations and a tiny strictly nonzero residual. No real model editing, trained quality improvement, or RSI claim.",
        "records": records,
    }
    output = here / f"protected_cell_edit_boundary_results_{version}.json"
    with output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({key: report[key] for key in (
        "target_version", "case_count", "passed_cases", "failed_cases", "passed",
        "target_source_sha256", "historical_result_unchanged_during_run")}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", choices=("v1", "v2"), required=True)
    raise SystemExit(run(parser.parse_args().target))
