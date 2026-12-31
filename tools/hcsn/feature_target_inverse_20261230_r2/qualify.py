"""Run target-only solves, archive outputs, then unlock truths for evaluation."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import time
import uuid

import mpmath as mp
import numpy as np

import fixtures
import solver as S


HERE, ROOT = S.HERE, S.ROOT


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint():
    paths = list(S.PINS) + list(S.C.PINS)
    paths += [HERE / name for name in ("solver.py", "fixtures.py", "qualify.py", "PROTOCOL_ZH.md", "THEOREM_ZH.md")]
    return {str(p.relative_to(ROOT)): sha(p) for p in dict.fromkeys(paths)}


def invalid_controls(engine, target):
    original = np.asarray(target, dtype=float)
    nan = original.copy(); nan[2] = np.nan
    infinite = original.copy(); infinite[4] = np.inf
    complex128 = original.astype(np.complex128); complex128[1] += 1j
    complex64 = original.astype(np.complex64)
    boolean = original.astype(object); boolean[3] = True
    probes = (
        ("complex128_nonzero", lambda: engine.solve(complex128)),
        ("complex64_zero_imaginary", lambda: engine.solve(complex64)),
        ("nan", lambda: engine.solve(nan)),
        ("infinity", lambda: engine.solve(infinite)),
        ("short_vector", lambda: engine.solve(original[:6])),
        ("matrix_shape", lambda: engine.solve(original.reshape(1, 7))),
        ("boolean_element", lambda: engine.solve(boolean)),
        ("complex_tolerance", lambda: engine.solve(target, tolerance=1e-18 + 1j)),
        ("nan_tolerance", lambda: engine.solve(target, tolerance=np.nan)),
        ("nonpositive_tolerance", lambda: engine.solve(target, tolerance=0)),
        ("fractional_iteration_limit", lambda: engine.solve(target, max_iterations=2.5)),
        ("outside_initial", lambda: engine.solve(target, initial=["2e-5"] + ["0"] * 6)),
        ("nonfinite_initial", lambda: engine.solve(target, initial=nan)),
    )
    before, rows = len(engine.oracle.calls), []
    for name, call in probes:
        try:
            call()
        except ValueError as error:
            rows.append({"name": name, "rejected": True, "exception": type(error).__name__, "message": str(error)})
        except Exception as error:
            rows.append({"name": name, "rejected": False, "exception": type(error).__name__, "message": str(error)})
        else:
            rows.append({"name": name, "rejected": False})
    budget = engine.solve(target, max_iterations=0)
    return {"invalid_input_rows": rows,
            "invalid_input_point_calls": len(engine.oracle.calls) - before,
            "zero_iteration_status": budget["status"],
            "zero_iteration_distance_bound": budget.get("root_distance_simple_upper"),
            "zero_iteration_new_calls": budget["new_oracle_calls"],
            "passed": all(row["rejected"] for row in rows)
                      and len(engine.oracle.calls) == before
                      and budget["status"] == "iteration_budget_exhausted"}


def blind_evaluation(engine, target_rows, solutions, truth_records):
    rows = []
    for target, solved in zip(target_rows, solutions):
        name, truth = target["name"], truth_records[target["name"]]
        if truth["coordinates"] is None:
            rows.append({"name": name, "status": solved["status"],
                         "expected_status": truth["expected_solver_status"],
                         "passed": solved["status"] == truth["expected_solver_status"]})
            continue
        if solved["status"] != "converged":
            rows.append({"name": name, "status": solved["status"], "passed": False})
            continue
        actual = truth["coordinates"]
        values = engine.oracle.observe(actual, "blind_truth_evaluation")
        raw, residual = engine.residual(target["target"], values)
        truth_root_shift = (S.norm_upper(residual) / (1 - engine.q)).b
        final_error = S.norm_upper([mp.iv.mpf(a) - mp.iv.mpf(b) for a, b in zip(solved["coordinates"], actual)])
        linear = solved["one_linear_edit"]
        linear_error = S.norm_upper([mp.iv.mpf(a) - mp.iv.mpf(b) for a, b in zip(linear["coordinates"], actual)])
        total = (mp.iv.mpf(solved["root_distance_simple_upper"]) + truth_root_shift).b
        sufficient = bool(final_error <= total)
        rows.append({"name": name, "status": solved["status"],
                     "added_noise_design_scale": truth["added_observation_noise_scale"],
                     "updates": solved["updates"], "solver_new_point_calls": solved["new_oracle_calls"],
                     "solve_seconds": solved["seconds"],
                     "true_coordinates_used_only_now": actual,
                     "target_to_truth_observation_error_upper": str(S.norm_upper(raw)),
                     "target_root_to_truth_distance_upper": str(truth_root_shift),
                     "final_root_distance_simple_upper": solved["root_distance_simple_upper"],
                     "final_to_truth_distance_upper": str(final_error),
                     "predicted_final_to_truth_distance_upper": str(total),
                     "one_linear_edit_root_distance_simple_upper": linear["root_distance_simple_upper"],
                     "one_linear_edit_to_truth_distance_upper": str(linear_error),
                     "one_linear_edit_diagnostic_point_calls": linear["cumulative_new_oracle_calls"],
                     "one_linear_edit_diagnostic_seconds": linear["seconds_since_solve_start"],
                     "final_bound_smaller_than_linear": solved["root_distance_simple_upper"] < linear["root_distance_simple_upper"],
                     "passed": sufficient and solved["root_distance_simple_upper"] <= 1e-18
                               and solved["root_distance_simple_upper"] < linear["root_distance_simple_upper"]})
    return rows


def run(directory, source_commit):
    started, started_at = time.perf_counter(), datetime.now(timezone.utc).isoformat()
    before = fingerprint()
    generation = fixtures.write(directory)
    stages = [{"stage": "targets_and_truth_files_written", "seconds": time.perf_counter() - started}]
    target_path, truth_path, output_path = (directory / name for name in ("TARGETS.json", "TRUTHS.json", "SOLUTIONS.json"))
    target_rows = json.loads(target_path.read_text())["targets"]
    stages.append({"stage": "targets_loaded_truths_not_loaded", "target_sha256": sha(target_path),
                   "seconds": time.perf_counter() - started})
    oracle = S.Oracle(maximum_calls=160, maximum_seconds=180., started=started)
    engine = S.TargetInverse(oracle)
    solutions = []
    for row in target_rows:
        result = engine.solve(row["target"])
        solutions.append(result)
        print(json.dumps({"target": row["name"], "status": result["status"],
                          "updates": result["updates"], "new_point_calls": result["new_oracle_calls"]}), flush=True)
    if output_path.exists():
        raise ValueError("Refuse overwriting existing solver outputs")
    output_path.write_text(json.dumps({"schema": "hepta.hcsn.target-inverse.solutions.v1",
                                      "target_file_sha256": sha(target_path),
                                      "results": [{"name": row["name"], "result": value}
                                                  for row, value in zip(target_rows, solutions)]},
                                     indent=2, allow_nan=False) + "\n")
    solution_hash = sha(output_path)
    stages.append({"stage": "all_solver_outputs_saved_before_truth_read",
                   "solution_sha256": solution_hash, "seconds": time.perf_counter() - started})
    truths = json.loads(truth_path.read_text())["truths"]
    stages.append({"stage": "truths_loaded_for_blind_evaluation",
                   "truth_sha256": sha(truth_path), "seconds": time.perf_counter() - started})
    oracle.check_budget()
    comparison = blind_evaluation(engine, target_rows, solutions, truths)
    oracle.check_budget()
    invalid = invalid_controls(engine, target_rows[1]["target"])
    checks = {
        "all_five_predeclared_positive_targets_solved": all(solutions[i]["status"] == "converged" for i in range(5)),
        "unverified_target_distinguished_from_no_root": solutions[5]["status"] == "self_map_not_verified"
                                                        and solutions[6]["status"] == "proved_no_root_in_box",
        "blind_errors_and_linear_comparison": all(row["passed"] for row in comparison),
        "input_and_iteration_controls": invalid["passed"],
        "all_returned_points_remain_in_box": all(S.in_box(row["coordinates"]) for result in solutions for row in result["trace"]),
        "sources_and_archived_outputs_unchanged": before == fingerprint() and sha(output_path) == solution_hash,
        "declared_call_and_time_budget": len(oracle.calls) <= 160 and time.perf_counter() - started <= 180.,
    }
    artifacts = {name: sha(directory / name) for name in ("TARGETS.json", "TRUTHS.json", "SOLUTIONS.json")}
    return {"schema": "hepta.hcsn.target-inverse.qualification.v1",
            "execution_id": os.environ.get("HCSN_EXECUTION_ID", str(uuid.uuid4())),
            "started_at_utc": started_at, "provider": os.environ.get("HCSN_EXECUTION_PROVIDER", "unspecified CPU"),
            "source_commit": source_commit, "source_sha256": before,
            "frozen_proof_sha256": S.PINS[S.PROOF],
            "fixed_point_contract": {"radius_z": S.RHO, "q_bound": S.QBAR,
                                     "selfmap_displacement_threshold": "5e-6",
                                     "outside_image_displacement_threshold": "1.5e-5",
                                     "target_tolerance": "1e-18", "maximum_updates": 24},
            "generation": generation, "stages": stages,
            "target_statuses": [{"name": row["name"], "status": value["status"],
                                 "updates": value["updates"], "new_point_calls": value["new_oracle_calls"]}
                                for row, value in zip(target_rows, solutions)],
            "blind_evaluation": comparison, "invalid_controls": invalid,
            "oracle_calls": oracle.calls, "strict_point_value_calls": len(oracle.calls),
            "shared_center_calls": sum(row["purpose"] == "shared_center" for row in oracle.calls),
            "solver_iteration_calls": sum(row["purpose"] == "solver_iteration" for row in oracle.calls),
            "blind_evaluation_calls": sum(row["purpose"] == "blind_truth_evaluation" for row in oracle.calls),
            "artifact_sha256": artifacts, "runtime_seconds": time.perf_counter() - started,
            "environment": {"python": platform.python_version(), "numpy": np.__version__, "mpmath": mp.__version__,
                            "openblas_threads": os.environ.get("OPENBLAS_NUM_THREADS"),
                            "omp_threads": os.environ.get("OMP_NUM_THREADS")},
            "budget": {"maximum_strict_point_value_calls": 160, "pre_step_seconds": 180,
                       "external_timeout_seconds": 240},
            "cost_scope": "One execution; shared center counted once, every iterative and blind-evaluation point query logged. Scalar fixture-generation calls separately counted. Not a statistical performance or semantic-editing result.",
            "checks": checks, "accepted": all(checks.values())}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if len(args.source_commit) != 40 or any(c not in "0123456789abcdef" for c in args.source_commit):
        raise ValueError("Full lowercase source commit required")
    result = run(args.output_dir, args.source_commit)
    destination = args.output_dir / "RESULTS.json"
    if destination.exists():
        raise ValueError("Refuse overwriting qualification result")
    destination.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: result[key] for key in ("execution_id", "accepted", "strict_point_value_calls", "runtime_seconds", "checks")}))
    raise SystemExit(0 if result["accepted"] else 1)
