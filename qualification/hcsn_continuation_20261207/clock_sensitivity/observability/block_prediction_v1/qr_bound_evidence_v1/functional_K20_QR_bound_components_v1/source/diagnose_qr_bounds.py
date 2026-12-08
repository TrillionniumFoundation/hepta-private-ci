"""One frozen read-only pass over the original eight QR curvature checkpoints."""
import argparse
import hashlib
import importlib.util
import os
from pathlib import Path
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
    inputs = module("qr_bound_original_inputs", "qr_bound_inputs.py")
    math = module("qr_bound_read_only_arithmetic", "qr_bound_math.py")
    journal = module("qr_bound_durable_journal", "step_journal.py")
    args.output.mkdir()
    began = time.perf_counter()
    cost, checks, reads, rows = inputs.new_cost(), [], [], []
    try:
        started = time.perf_counter()
        source = {}
        for path in sorted(Path(__file__).parent.iterdir()):
            if path.is_file():
                raw = path.read_bytes()
                source[path.name] = hashlib.sha256(raw).hexdigest()
                cost["source_sha_bytes"] += len(raw)
                cost["source_sha_files"] += 1
        cost["source_sha_seconds"] += time.perf_counter() - started
        loaded, original, original_return = inputs.load_all(cost, checks, reads)
        journal.write_new(args.output / "SOURCE_AND_INPUTS.json", journal.encode({"source_commit": args.source_commit,
            "source_files": source, "input_checks": checks, "array_reads": reads}), cost)
        journal.sync_directory(args.output)
        previous = None
        for endpoint, saved, old_record in loaded:
            name = f"{endpoint['seed']}__{endpoint['model']}"
            before, member_started = dict(cost), time.perf_counter()
            step = journal.StepJournal(args.output / name, {"schema": "hepta.K20-read-only-QR-bound-intent.v1",
                "source_commit": args.source_commit, "seed": endpoint["seed"], "model": endpoint["model"],
                "original_checkpoint_manifest": endpoint["manifest"]["sha256"], "previous_bound_checkpoint": previous,
                "new_decompositions_allowed": False, "new_solves_allowed": False, "new_fit_allowed": False,
                "rho_zero_is_conditional_only": True, "old_UNRESOLVED_may_be_rewritten": False}, cost)
            arrays, unexpected = {}, None
            row = {"seed": endpoint["seed"], "model": endpoint["model"], "status": "ATTEMPT_STARTED"}
            try:
                math.diagnose(saved, old_record, arrays, cost, row)
                row["status"] = "OBSERVED_CONDITIONAL_BOUND_COMPONENTS"
            except Exception as error:
                row.update({"status": "FAILED_NUMERICAL_DIAGNOSTIC", "error_type": type(error).__name__,
                    "error": str(error), "traceback": traceback.format_exc(), "retry_authorized": False})
                if not isinstance(error, (ArithmeticError, ValueError)):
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
                raise RuntimeError("unexpected_program_failure_partial_retained") from unexpected
        caps = {"matrix_calls": 80, "matrix_scalar_multiplies": 8 * math.MULTIPLIES_PER_POINT,
            "kronecker_calls": 16, "kronecker_scalar_multiplies": 8 * (700 * 9 + 676 * 16),
            "norm_calls": 104, "decoded_arrays": 104, "decoded_bytes": 27074112, "scalar_formula_blocks": 8}
        if any(cost[key] > cap for key, cap in caps.items()) or len(rows) != 8:
            raise RuntimeError("predeclared_read_only_caps")
        result = {"schema": "hepta.K20-read-only-QR-bound.v1", "source_commit": args.source_commit,
            "rows": rows, "cost_before_summary_io": dict(cost), "caps": caps, "source_checks": checks, "array_reads": reads,
            "original_curvature_cost_before_summary_io": original["cost_before_summary_io"],
            "original_curvature_cost_including_summary_io": original_return["cost_including_summary_io"],
            "original_K20_cost_including_summary_io": original["original_K20_cost_including_summary_io"],
            "original_K20_gradient_cost": original["original_K20_gradient_cost"],
            "original_named_upstream_branch_ledger": original["original_named_upstream_branch_ledger"],
            "new_decompositions": 0, "new_linear_solves": 0, "new_predictive_fits": 0,
            "corrected_u_formed": False, "new_parameter_updates": 0, "new_trial_or_family_risk_evaluations": 0,
            "target_arrays_decoded": 0, "future_arrays_read": 0, "new_teacher_calls": 0,
            "new_encoder_steps": 0, "new_scientific_cohorts": 0, "interval_certified": False,
            "rho_zero_only_conditional_component": True, "old_UNRESOLVED_rewritten": False,
            "original_unknown_directory_absent_after": inputs.original_unknown_absent(),
            "authority": "UNANCHORED", "utility": "HOLD", "adoption": "HOLD", "retention": "NOT_ASSESSED",
            "old_clock_observed": 5, "old_clock_unknown": 1, "original_TRAIN_execution_cost": "UNKNOWN",
            "original_K3_missing_timings": "MISSING", "pid": os.getpid(), "python": sys.version, "numpy": np.__version__,
            "seconds_before_summary_io": time.perf_counter() - began, "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        journal.write_new(args.output / "RESULTS.json", journal.encode(result), cost)
        journal.sync_directory(args.output)
        print(journal.encode({"rows": [{key: r.get(key) for key in ("seed", "model", "status", "conditional_rho0_estimates",
            "raw_true_min", "raw_true_max", "conditional_component_sign_counts_NOT_CERTIFIED")} for r in rows],
            "cost_including_summary_io": cost, "seconds_including_summary_io": time.perf_counter() - began,
            "original_unknown_directory_absent_after": result["original_unknown_directory_absent_after"],
            "pid": os.getpid(), "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}).decode(), flush=True)
        return 0 if all(r["status"] == "OBSERVED_CONDITIONAL_BOUND_COMPONENTS" for r in rows) and result["original_unknown_directory_absent_after"] else 2
    except Exception as error:
        journal.write_new(args.output / "FAILURE.json", journal.encode({"error_type": type(error).__name__,
            "error": str(error), "traceback": traceback.format_exc(), "cost_at_failure": cost,
            "completed_members": rows, "input_checks": checks, "array_reads": reads,
            "seconds": time.perf_counter() - began, "retry_authorized": False}), cost)
        journal.sync_directory(args.output)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
