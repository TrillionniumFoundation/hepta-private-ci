"""One fixed read-only pass over eight original K20 endpoints, with durable evidence."""
import argparse
import hashlib
import importlib.util
from pathlib import Path
import os
import resource
import sys
import time
import traceback

import numpy as np


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    inputs = module("curvature_original_inputs", "curvature_inputs.py")
    math = module("curvature_read_only_algebra", "curvature_math.py")
    journal = module("curvature_durable_journal", "step_journal.py")
    args.output.mkdir()
    began = time.perf_counter()
    cost, checks, reads, rows = inputs.new_cost(), [], [], []
    source = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(__file__).parent.iterdir()) if p.is_file()}
    try:
        loaded, original, complete_original_return = inputs.load_all(cost, checks, reads)
        journal.write_new(args.output / "SOURCE_AND_INPUTS.json", journal.encode({"source_commit": args.source_commit,
            "source_files": source, "input_checks": checks, "array_reads": reads}), cost)
        journal.sync_directory(args.output)
        previous = None
        for endpoint, native, saved in loaded:
            name = f"{endpoint['seed']}__{endpoint['model']}"
            before = dict(cost)
            member_started = time.perf_counter()
            step = journal.StepJournal(args.output / name, {"schema": "hepta.K20-read-only-curvature-intent.v1",
                "source_commit": args.source_commit, "seed": endpoint["seed"], "model": endpoint["model"],
                "original_checkpoint_manifest": endpoint["manifest_sha256"], "previous_diagnostic_checkpoint": previous,
                "target_arrays_allowed": False, "new_fits_allowed": False, "new_parameter_updates_allowed": False}, cost)
            arrays = {}
            row = {"seed": endpoint["seed"], "model": endpoint["model"], "status": "ATTEMPT_STARTED"}
            unexpected = None
            try:
                math.diagnose(native, saved, endpoint, arrays, cost, row)
                row["status"] = "OBSERVED_FIXED_ENDPOINT"
            except Exception as error:
                row.update({"status": "FAILED_NUMERICAL_DIAGNOSTIC", "error_type": type(error).__name__,
                    "error": str(error), "traceback": traceback.format_exc(), "retry_authorized": False})
                if not isinstance(error, (ArithmeticError, ValueError, np.linalg.LinAlgError)):
                    unexpected = error
            row["cost_before_checkpoint"] = {key: cost[key] - before[key] for key in cost}
            row["seconds_before_checkpoint"] = time.perf_counter() - member_started
            checkpoint = step.seal(row, arrays)
            previous = checkpoint["manifest_sha256"]
            row["checkpoint"] = checkpoint
            row["cost_including_checkpoint"] = {key: cost[key] - before[key] for key in cost}
            row["seconds_including_checkpoint"] = time.perf_counter() - member_started
            rows.append(row)
            if unexpected is not None:
                raise RuntimeError("unexpected_program_error_original_partial_retained") from unexpected
        caps = {"attempted_thin_qr": 8, "attempted_complete_qr": 8, "attempted_svd": 8,
            "attempted_eigh": 24, "attempted_diagnostic_solve": 8, "gauge_checks": 72}
        if any(cost[key] > cap for key, cap in caps.items()) or len(rows) != 8:
            raise RuntimeError("predeclared_read_only_caps")
        result = {"schema": "hepta.K20-read-only-reduced-curvature.v1", "source_commit": args.source_commit,
            "rows": rows, "cost_before_summary_io": dict(cost), "caps": caps, "source_checks": checks, "array_reads": reads,
            "original_K20_cost_before_summary_io": original["cost_before_summary_io"],
            "original_K20_cost_including_summary_io": complete_original_return["cost_including_summary_io"],
            "original_K20_gradient_cost": complete_original_return["gradient_cost"],
            "original_named_upstream_branch_ledger": original["upstream_cost_ledger"],
            "new_predictive_fits": 0, "new_parameter_updates": 0, "new_candidate_objective_or_family_risk_evaluations": 0,
            "same_point_residual_norms_for_bounds_are_charged": True,
            "target_arrays_decoded": 0, "future_arrays_read": 0, "new_teacher_calls": 0, "new_encoder_steps": 0,
            "new_scientific_cohorts": 0, "interval_certified": False, "all_arithmetic_and_diagnostic_linear_solves_charged": True,
            "original_unknown_directory_absent_after": inputs.original_unknown_absent(),
            "authority": "UNANCHORED", "utility": "HOLD", "adoption": "HOLD", "retention": "NOT_ASSESSED",
            "old_clock_observed": 5, "old_clock_unknown": 1, "original_TRAIN_execution_cost": "UNKNOWN",
            "original_K3_missing_timings": "MISSING", "pid": os.getpid(), "python": sys.version, "numpy": np.__version__,
            "seconds_before_summary_io": time.perf_counter() - began, "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        journal.write_new(args.output / "RESULTS.json", journal.encode(result), cost)
        journal.sync_directory(args.output)
        print(journal.encode({"rows": [{"seed": r["seed"], "model": r["model"], "status": r["status"],
            "linear_elimination_sensitivity": r.get("linear_elimination_sensitivity"),
            "spectra": {k: {"min": v["values"][0], "max": v["values"][-1], "raw_signs": v["raw_numerical_sign_counts"],
                "sensitivity_signs": v["sensitivity_sign_counts"], "raw_positive_condition": v["positive_condition_at_raw_scale"]}
                for k, v in r.get("spectra", {}).items()}} for r in rows],
            "cost_including_summary_io": cost, "seconds_including_summary_io": time.perf_counter() - began,
            "original_unknown_directory_absent_after": result["original_unknown_directory_absent_after"],
            "pid": os.getpid(), "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}).decode(), flush=True)
        return 0 if all(r["status"] == "OBSERVED_FIXED_ENDPOINT" for r in rows) and result["original_unknown_directory_absent_after"] else 2
    except Exception as error:
        failure = {"error_type": type(error).__name__, "error": str(error), "traceback": traceback.format_exc(),
            "cost_at_failure": cost, "completed_members": rows, "input_checks": checks, "array_reads": reads,
            "seconds": time.perf_counter() - began, "retry_authorized": False}
        journal.write_new(args.output / "FAILURE.json", journal.encode(failure), cost)
        journal.sync_directory(args.output)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
