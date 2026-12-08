"""One frozen pass over eight original directions, with no model proposals."""
import argparse
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

SOURCE_FILES = frozenset(("gn_protection_inputs.py", "gn_protection_math.py", "diagnose_gn_protection.py",
    "step_journal.py", "GN_DIRECTION_PROTECTION_INPUTS.json", "GN_DIRECTION_PROTECTION_PROTOCOL.zh-CN.md",
    "PROTECTED_TRAIN_DESCENT_PROOF.zh-CN.md"))
UNKNOWN = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2/observability_train_v1")


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify_sources(expected_sha, expected_commit, cost):
    began, cpu = time.perf_counter(), time.process_time()
    try:
        cost["source_manifest_read_attempts"] = cost.get("source_manifest_read_attempts", 0) + 1
        raw = Path(__file__).with_name("SOURCE_PINS.json").read_bytes()
        cost["source_manifest_bytes_read_and_hashed"] = cost.get("source_manifest_bytes_read_and_hashed", 0) + len(raw)
        if hashlib.sha256(raw).hexdigest() != expected_sha:
            raise ValueError("complete approved source manifest differs")
        pins = json.loads(raw)
        if set(pins["files"]) != SOURCE_FILES or pins["source_commit"] != expected_commit:
            raise ValueError("exact frozen diagnostic source roster and commit required")
        for name, expected in pins["files"].items():
            source = Path(__file__).with_name(name).read_bytes()
            cost["source_bytes_hashed"] = cost.get("source_bytes_hashed", 0) + len(source)
            cost["source_files_hashed"] = cost.get("source_files_hashed", 0) + 1
            if len(source) != expected["bytes"] or hashlib.sha256(source).hexdigest() != expected["sha256"]:
                raise ValueError("approved diagnostic source bytes differ")
        return pins
    finally:
        cost["source_verification_wall_seconds"] = cost.get("source_verification_wall_seconds", 0.0) + time.perf_counter() - began
        cost["source_verification_CPU_seconds"] = cost.get("source_verification_CPU_seconds", 0.0) + time.process_time() - cpu


def source_inputs_unchanged(arrays, point, cost):
    began, cpu = time.perf_counter(), time.process_time()
    try:
        for descriptor in point["selected_arrays"]:
            alias = descriptor["alias"]
            if alias not in arrays:
                continue  # A failed decode can return a proper prefix; never invent it.
            array = arrays[alias]
            raw = array.tobytes(order="C")
            cost["post_diagnostic_input_bytes_hashed"] = cost.get("post_diagnostic_input_bytes_hashed", 0) + len(raw)
            if list(array.shape) != descriptor["shape"] or array.dtype.str != "<f8" or \
                len(raw) != descriptor["bytes"] or hashlib.sha256(raw).hexdigest() != descriptor["raw_sha256"]:
                raise ValueError("diagnostic changed an original input array")
    finally:
        cost["post_diagnostic_identity_wall_seconds"] = cost.get("post_diagnostic_identity_wall_seconds", 0.0) + time.perf_counter() - began
        cost["post_diagnostic_identity_CPU_seconds"] = cost.get("post_diagnostic_identity_CPU_seconds", 0.0) + time.process_time() - cpu


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--source-manifest-sha256", required=True)
    args = parser.parse_args()
    began, cpu = time.perf_counter(), time.process_time()
    owned = False
    journal, numpy = None, None
    arrays, active, audit, rows = {}, {}, {}, []
    cost = {key: 0 for key in ("journal_bytes_written", "journal_files_written", "journal_write_seconds",
        "journal_encode_seconds", "journal_raw_array_bytes", "journal_readback_bytes", "journal_readback_files",
        "journal_readback_seconds", "journal_completed_checkpoints")}
    try:
        args.output.mkdir()  # No handler may write here unless THIS mkdir succeeds.
        owned = True
        if sys.version_info[:3] != (3, 14, 4) or sys.byteorder != "little" or not sys.dont_write_bytecode:
            raise ValueError("frozen Python3.14.4 little-endian no-bytecode runtime required")
        if any(os.environ.get(name) != "1" for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")):
            raise ValueError("original single-BLAS environment required")
        if UNKNOWN.exists():
            raise RuntimeError("original UNKNOWN output appeared; do not merge or execute replacement")
        pins = verify_sources(args.source_manifest_sha256, args.source_commit, cost)
        journal = load("gn_protection_fixed_journal", "step_journal.py")
        inputs = load("gn_protection_fixed_reader", "gn_protection_inputs.py")
        mathematics = load("gn_protection_fixed_contractions", "gn_protection_math.py")
        numpy = mathematics.np
        if numpy.__version__ != "2.3.5":
            raise ValueError("original NumPy2.3.5 required")
        reader = inputs.FrozenDirectionReader(cost, audit)
        plan = reader.prepare(Path(__file__).parent)
        journal.write_new(args.output / "SOURCE_AND_INPUTS.json", journal.encode({"source_commit": args.source_commit,
            "source_manifest_sha256": args.source_manifest_sha256, "source_pins": pins,
            "original_input_plan_sha256": inputs.INPUT_SHA, "complete_input_preflight": audit,
            "cost_before_record": dict(cost), "original_UNKNOWN_output_absent": True}), cost)
        journal.sync_directory(args.output)
        previous = None
        for point in plan["points"]:
            arrays, active = {}, {"point": point["point"], "status": "ATTEMPT_STARTED"}
            before, started, member_cpu = dict(cost), time.perf_counter(), time.process_time()
            step = journal.StepJournal(args.output / point["point"], {"schema": "hepta.original-GN-protection-direction-intent.v1",
                "source_commit": args.source_commit, "source_manifest_sha256": args.source_manifest_sha256,
                "original_point": point["point"], "original_checkpoints": point["checkpoints"],
                "original_input_plan_sha256": inputs.INPUT_SHA, "previous_checkpoint": previous,
                "new_fit_direction_candidate_or_future_allowed": False}, cost)
            try:
                returned = reader.load_next(arrays)
                if returned["point"] != point["point"]:
                    raise RuntimeError("one original point per fixed roster entry required")
                original = {alias: arrays[alias] for alias in inputs.SPECS}
                mathematics.diagnose(original, point, cost, arrays, active)
                source_inputs_unchanged(arrays, point, cost)
            except Exception as error:
                active.update({"status": "FAILED_ORIGINAL_DIRECTION_DIAGNOSTIC", "error_type": type(error).__name__,
                    "error": str(error), "traceback": traceback.format_exc(), "retry_authorized": False})
            size = sum(array.nbytes for array in arrays.values())
            if size > 4 * 1024 * 1024:
                active.update({"status": "RAW_ARRAY_CAP_EXCEEDED", "actual_raw_array_bytes": size})
            active.update({"cost_before_checkpoint": {key: value - before.get(key, 0) for key, value in cost.items()},
                "wall_seconds_before_checkpoint": time.perf_counter() - started,
                "CPU_seconds_before_checkpoint": time.process_time() - member_cpu,
                "raw_array_bytes_before_checkpoint": size})
            checkpoint = step.seal(active, arrays)
            previous = checkpoint["manifest_sha256"]
            active.update({"checkpoint": checkpoint, "cost_including_checkpoint": {key: value - before.get(key, 0) for key, value in cost.items()},
                "wall_seconds_including_checkpoint": time.perf_counter() - started,
                "CPU_seconds_including_checkpoint": time.process_time() - member_cpu})
            rows.append(active)
            arrays, active = {}, {}
        caps = {"matrix_attempts": 32, "matrix_scalar_multiplies": 3337408, "other_scalar_multiplies": 129232,
            "scalar_divisions": 32, "add_subtract_positions": 32640, "reduction_positions": 112768,
            "metadata_scalar_formula_operations": 1600,
            "selected_array_attempts": 64, "decoded_arrays": 64, "decoded_raw_bytes": 21996992,
            "input_finite_check_positions": 2749624, "same_point_saved_residual_J_reductions": 8,
            "same_point_J_directional_reductions": 8, "journal_raw_array_bytes": 32 * 1024 * 1024}
        cap_checks = {key: cost.get(key, 0) <= bound for key, bound in caps.items()}
        verify_sources(args.source_manifest_sha256, args.source_commit, cost)
        unknown_absent = not UNKNOWN.exists()
        complete = len(rows) == 8 and all(row["status"] == "RAW_APPROXIMATE_DIRECTIONAL_DIAGNOSTIC" for row in rows)
        complete_count_checks = {key: cost.get(key, 0) == expected for key, expected in caps.items()
            if key not in ("metadata_scalar_formula_operations", "journal_raw_array_bytes")} if complete else None
        result = {"schema": "hepta.original-GN-protection-direction-diagnostic.v1", "source_commit": args.source_commit,
            "source_manifest_sha256": args.source_manifest_sha256, "original_input_plan_sha256": inputs.INPUT_SHA,
            "rows": rows, "audit": audit, "cost_before_summary": dict(cost), "caps": caps, "cap_checks": cap_checks,
            "all_eight_complete": complete, "complete_count_checks": complete_count_checks,
            "original_UNKNOWN_output_absent_after": unknown_absent,
            "new_fits": 0, "new_directions": 0, "new_candidates": 0, "future_queries": 0, "teacher_queries": 0,
            "new_decompositions": 0, "new_solves": 0, "new_model_forward_objectives": 0,
            "saved_residual_quadratic_reductions_are_new_paid_work": True, "interval_certificate": False,
            "strict_cause_identified": False, "authority": "UNANCHORED", "adoption": "HOLD", "retention": "NOT_ASSESSED",
            "cost_context": {"original_complete_collection": plan["complete_collection"],
                "original_archive_indices": plan["original_archive_indices"],
                "original_TRAIN_execution_cost": "UNKNOWN", "old_K3_step_timings": "MISSING",
                "whole_project_cost_claim": False, "upstream_cost_not_zeroed": True},
            "pid": os.getpid(), "python": sys.version, "numpy": numpy.__version__,
            "wall_seconds_before_summary": time.perf_counter() - began, "CPU_seconds_before_summary": time.process_time() - cpu,
            "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        journal.write_new(args.output / "RESULTS.json", journal.encode(result), cost)
        journal.sync_directory(args.output)
        print(journal.encode({"source_commit": args.source_commit, "all_eight_complete": complete,
            "rows": [{key: row.get(key) for key in ("point", "status", "protected_components", "total_J")} for row in rows],
            "cap_checks": cap_checks, "complete_count_checks": complete_count_checks,
            "cost_including_summary": cost, "wall_seconds_including_summary": time.perf_counter() - began,
            "CPU_seconds_including_summary": time.process_time() - cpu, "original_UNKNOWN_output_absent_after": unknown_absent,
            "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}).decode(), flush=True)
        return 0 if complete and all(cap_checks.values()) and all(complete_count_checks.values()) and unknown_absent else 2
    except BaseException as error:
        failure = {"error_type": type(error).__name__, "error": str(error), "traceback": traceback.format_exc(),
            "owned_output_created_by_this_invocation": owned, "completed_rows": rows, "active_partial": active,
            "audit": audit, "cost_at_failure": dict(cost), "wall_seconds": time.perf_counter() - began,
            "CPU_seconds": time.process_time() - cpu, "retry_authorized": False}
        if owned:
            if journal is not None:
                if arrays:
                    buffer = io.BytesIO()
                    saved = time.perf_counter()
                    numpy.savez_compressed(buffer, **arrays)
                    cost["journal_encode_seconds"] += time.perf_counter() - saved
                    cost["journal_raw_array_bytes"] += sum(array.nbytes for array in arrays.values())
                    journal.write_new(args.output / "UNSEALED_PARTIAL_ARRAYS.npz", buffer.getvalue(), cost)
                failure["cost_after_partial_array_persistence"] = dict(cost)
                journal.write_new(args.output / "FAILURE.json", journal.encode(failure), cost)
                journal.sync_directory(args.output)
            else:
                raw = (json.dumps(failure, indent=2, allow_nan=False) + "\n").encode()
                with (args.output / "FAILURE.json").open("xb") as stream:
                    stream.write(raw)
                    stream.flush()
                    os.fsync(stream.fileno())
        raise


if __name__ == "__main__":
    raise SystemExit(main())
