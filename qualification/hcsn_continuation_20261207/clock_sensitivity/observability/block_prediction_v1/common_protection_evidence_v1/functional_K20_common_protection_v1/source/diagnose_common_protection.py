"""One fixed eight-point common-direction diagnostic; never a model fit."""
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

SOURCE_FILES = frozenset(("gn_protection_inputs.py", "GN_DIRECTION_PROTECTION_INPUTS.json", "step_journal.py",
    "prepare_common_protection_inputs.py", "common_protection_inputs.py", "COMMON_PROTECTION_INPUTS.json",
    "common_protection_ops.py", "common_protection_gradients.py", "common_protection_supports.py",
    "common_protection_direction.py", "common_protection_limits.py", "common_protection_evidence.py",
    "diagnose_common_protection.py", "COMMON_PROTECTION_DIRECTION_PROOF.zh-CN.md",
    "COMMON_PROTECTION_DIRECTION_PROTOCOL.zh-CN.md", "COMMON_PROTECTION_OPERATION_BUDGET.json",
    "GN_PROTECTION_COLLECTION.json", "JOINT_STEP_COLLECTION.json", "GN_BCD_COLLECTION.json"))
UNKNOWN = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2/observability_train_v1")


def load(name):
    specification = importlib.util.spec_from_file_location("frozen_" + name, Path(__file__).with_name(name + ".py"))
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def verify_sources(args, cost):
    began, cpu = time.perf_counter(), time.process_time()
    try:
        raw = Path(__file__).with_name("SOURCE_PINS.json").read_bytes()
        cost["source_manifest_bytes_hashed"] = cost.get("source_manifest_bytes_hashed", 0) + len(raw)
        if hashlib.sha256(raw).hexdigest() != args.source_manifest_sha256:
            raise ValueError("exact reviewed complete source manifest required")
        pins = json.loads(raw)
        if set(pins["files"]) != SOURCE_FILES or pins["source_commit"] != args.source_commit:
            raise ValueError("exact reviewed source roster and commit required")
        for name, pin in pins["files"].items():
            with Path(__file__).with_name(name).open("rb") as stream:
                raw = stream.read(pin["bytes"] + 1)
            cost["source_bytes_hashed"] = cost.get("source_bytes_hashed", 0) + len(raw)
            cost["source_files_hashed"] = cost.get("source_files_hashed", 0) + 1
            if len(raw) != pin["bytes"] or hashlib.sha256(raw).hexdigest() != pin["sha256"]:
                raise ValueError("frozen source file differs: " + name)
        return pins
    finally:
        for key, value in (("wall_seconds", time.perf_counter() - began), ("CPU_seconds", time.process_time() - cpu)):
            field = "source_verification_" + key
            cost[field] = cost.get(field, 0.0) + value


def verify_original_arrays(arrays, supplemental, original, cost, returned):
    began, cpu = time.perf_counter(), time.process_time()
    try:
        for desc in original["selected_arrays"] + supplemental["additional_arrays"]:
            alias = desc["alias"]
            if alias not in arrays:
                returned.append({"alias": alias, "status": "NOT_RETURNED_AFTER_FAILED_DECODE"})
                continue
            value = arrays[alias]
            raw = value.tobytes(order="C")
            digest = hashlib.sha256(raw).hexdigest()
            cost["post_original_bytes_hashed"] = cost.get("post_original_bytes_hashed", 0) + len(raw)
            returned.append({"alias": alias, "raw_bytes": len(raw), "raw_sha256": digest})
            if value.dtype.str != "<f8" or list(value.shape) != desc["shape"] or \
                len(raw) != desc["bytes"] or digest != desc["raw_sha256"]:
                raise ValueError("an original immutable cached array changed: " + alias)
        return returned
    finally:
        for key, value in (("wall_seconds", time.perf_counter() - began), ("CPU_seconds", time.process_time() - cpu)):
            field = "post_original_" + key
            cost[field] = cost.get(field, 0.0) + value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--source-manifest-sha256", required=True)
    args = parser.parse_args()
    began, cpu = time.perf_counter(), time.process_time()
    owned, evidence, journal, numpy = False, None, None, None
    cost, audit, rows = {}, {}, []
    try:
        args.output.mkdir()
        owned = True
        if sys.version_info[:3] != (3, 14, 4) or sys.byteorder != "little" or not sys.dont_write_bytecode:
            raise ValueError("original Python3.14.4 little-endian no-bytecode runtime required")
        if any(os.environ.get(k) != "1" for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")):
            raise ValueError("frozen single-BLAS runtime required")
        if UNKNOWN.exists():
            raise RuntimeError("original UNKNOWN output appeared; no merge or new execution allowed")
        pins = verify_sources(args, cost)
        journal, inputs, operations = load("step_journal"), load("common_protection_inputs"), load("common_protection_ops")
        gradient, supports, direction = load("common_protection_gradients"), load("common_protection_supports"), load("common_protection_direction")
        limits, storage = load("common_protection_limits"), load("common_protection_evidence")
        numpy = operations.np
        if numpy.__version__ != "2.3.5":
            raise ValueError("original NumPy2.3.5 required")
        cost.update({key: 0 for key in storage.JOURNAL_COUNTERS})
        evidence = storage.Evidence(args.output, cost, journal, operations.Operations, limits, args.source_commit, args.source_manifest_sha256)
        reader = inputs.CommonProtectionReader(cost, audit)
        plan = reader.prepare(Path(__file__).parent)
        evidence.write(args.output / "SOURCE_AND_INPUTS.json", {"source_pins": pins, "input_audit": audit,
            "input_sha256": inputs.INPUT_SHA, "cost_before_record": dict(cost), "original_UNKNOWN_output_absent": True})
        for point, base_point in zip(plan["points"], reader.base.plan["points"]):
            point_start, point_cpu, before = time.perf_counter(), time.process_time(), dict(cost)
            directory = evidence.begin_point(point["point"])
            original_arrays, state, checkpoints = {}, {}, []
            row = {"point": point["point"], "status": "HOLD_NOT_COMPLETED", "supports": []}
            def gradient_stage(op):
                returned, old = reader.load_next(original_arrays)
                if returned["point"] != point["point"] or old["point"] != point["point"]:
                    raise RuntimeError("fixed complete original point mismatch")
                state["original"] = {key: original_arrays[key] for key in (*reader.module.SPECS, *inputs.ADDITIONS)}
                return gradient.gradients(state["original"], point, op)
            # The input dictionary is also the stage's retained array set.
            g, failed, checkpoint = evidence.stage(directory, "gradients", point["point"], gradient_stage, original_arrays)
            checkpoints.append(checkpoint)
            if not failed:
                w, failed, checkpoint = evidence.stage(directory, "whitening", point["point"],
                    lambda op: supports.whiten(state["original"], g, op))
                checkpoints.append(checkpoint)
            candidates, completed_masks = [], []
            if not failed:
                for mask in range(1, 64):
                    candidate, failed, checkpoint = evidence.stage(directory, f"support{mask:02d}", point["point"],
                        lambda op, mask=mask: supports.support(mask, w, op))
                    checkpoints.append(checkpoint)
                    row["supports"].append({"mask": mask, "status": checkpoint["status"], "checkpoint": checkpoint,
                        "score": None if candidate is None else candidate["score"]})
                    if failed:
                        break
                    completed_masks.append(mask)
                    if candidate is not None:
                        candidates.append(candidate)
            if not failed:
                proposal, failed, checkpoint = evidence.stage(directory, "final_direction", point["point"],
                    lambda op: direction.select(state["original"], g, w, candidates, completed_masks, op))
                checkpoints.append(checkpoint)
                row["status"] = checkpoint["status"] if not failed else "HOLD_FAILED_FINAL_STAGE"
                row["direction_proposed"] = proposal is not None and not failed
            else:
                row["status"] = "HOLD_FAILED_STAGE_COMPLETE_PRIOR_RETURNS_RETAINED"
                row["direction_proposed"] = False
            row["original_array_postchecks"] = []
            evidence.active = {"point": point["point"], "stage": "original_array_postcheck", "point_partial": row}
            evidence.arrays = {key: original_arrays[key] for key in (*reader.module.SPECS, *inputs.ADDITIONS) if key in original_arrays}
            verify_original_arrays(original_arrays, point, base_point, cost, row["original_array_postchecks"])
            evidence.arrays = {}
            row.update({"completed_support_masks": completed_masks, "checkpoints": checkpoints,
                "cost_before_point_POST": {k: v - before.get(k, 0) for k, v in cost.items()},
                "wall_seconds_before_point_POST": time.perf_counter() - point_start,
                "CPU_seconds_before_point_POST": time.process_time() - point_cpu,
                "authority": "UNANCHORED", "adoption": "HOLD", "retention": "NOT_ASSESSED"})
            evidence.active = {"point": point["point"], "stage": "point_POST", "original_point_return": row}
            point_post = evidence.write(directory / "POINT_POST.json", row)
            row["point_post_receipt"] = point_post
            row["wall_seconds_including_point_POST"] = time.perf_counter() - point_start
            row["CPU_seconds_including_point_POST"] = time.process_time() - point_cpu
            rows.append(row)
            evidence.active = {}
        verify_sources(args, cost)
        cap_checks = {name: cost.get(name, 0) <= maximum for name, maximum in limits.CAPS.items()}
        result = {"schema": "hepta.common-protection-original-direction-diagnostic.v1", "source_commit": args.source_commit,
            "source_manifest_sha256": args.source_manifest_sha256, "input_sha256": inputs.INPUT_SHA,
            "rows": rows, "input_audit": audit, "completed_stage_chain": evidence.completed,
            "cost_before_summary": dict(cost), "caps": limits.CAPS, "cap_checks": cap_checks,
            "original_UNKNOWN_output_absent_after": not UNKNOWN.exists(),
            "all_8_full_support_sequences_completed": all(len(row["completed_support_masks"]) == 63 for row in rows),
            "unexpected_stage_failure": any(row["status"].startswith("HOLD_FAILED") for row in rows),
            "new_predictive_fits": 0, "new_finite_trials": 0, "new_future": 0, "new_teacher": 0,
            "new_encoder_kernel_science_N": 0, "old_named_fits": 832, "old_block_fits": 424,
            "target_dependent_gradient_and_support_search_are_paid_work": True,
            "original_UNKNOWN_cost": "UNKNOWN", "old_K3_step_times": "MISSING", "old_clock": "5 observed + 1 UNKNOWN",
            "authority": "UNANCHORED", "adoption": "HOLD", "retention": "NOT_ASSESSED",
            "interval_certificate": False, "whole_project_cost_claim": False,
            "pid": os.getpid(), "python": sys.version, "numpy": numpy.__version__,
            "wall_seconds_before_summary": time.perf_counter() - began,
            "CPU_seconds_before_summary": time.process_time() - cpu, "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        evidence.active = {"stage": "summary_POST", "original_summary": result}
        evidence.write(args.output / "RESULTS.json", result)
        evidence.active = {}
        print(journal.encode({"rows": [{k: r[k] for k in ("point", "status", "direction_proposed")} for r in rows],
            "cap_checks": cap_checks, "cost_including_summary": cost, "last_stage": evidence.previous,
            "wall_seconds_including_summary": time.perf_counter() - began,
            "CPU_seconds_including_summary": time.process_time() - cpu}).decode(), flush=True)
        return 0 if all(cap_checks.values()) and result["original_UNKNOWN_output_absent_after"] and \
            result["all_8_full_support_sequences_completed"] and not result["unexpected_stage_failure"] else 2
    except BaseException as error:
        failure = {"schema": "hepta.common-protection-original-failure.v1", "error_type": type(error).__name__,
            "error": str(error), "traceback": traceback.format_exc(), "owned_output_created": owned,
            "completed_rows": rows, "active_stage": evidence.active if evidence else None,
            "completed_stage_chain": evidence.completed if evidence else [], "input_audit": audit,
            "cost_at_failure": dict(cost), "wall_seconds": time.perf_counter() - began,
            "CPU_seconds": time.process_time() - cpu, "automatic_retry": False}
        # Send the original error/cost before any recovery I/O can also fail.
        print((journal.encode(failure).decode() if journal else json.dumps(failure, indent=2)), flush=True)
        if owned and evidence:
            try:
                if evidence.arrays:
                    buffer = io.BytesIO()
                    saving, saving_cpu = time.perf_counter(), time.process_time()
                    try:
                        numpy.savez_compressed(buffer, **evidence.arrays)
                    finally:
                        cost["partial_encode_wall_seconds"] = time.perf_counter() - saving
                        cost["partial_encode_CPU_seconds"] = time.process_time() - saving_cpu
                    cost["partial_array_raw_bytes"] = sum(array.nbytes for array in evidence.arrays.values())
                    journal.write_new(args.output / "UNSEALED_PARTIAL_ARRAYS.npz", buffer.getvalue(), cost)
                failure["cost_after_partial_preservation"] = dict(cost)
                evidence.write(args.output / "FAILURE.json", failure)
            except BaseException as preservation_error:
                print(journal.encode({"original_failure": failure, "preservation_error": str(preservation_error),
                    "actual_cost_after_preservation_error": cost}).decode(), flush=True)
        elif owned:
            raw = (json.dumps(failure, indent=2) + "\n").encode()
            with (args.output / "FAILURE.json").open("xb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
        raise


if __name__ == "__main__":
    raise SystemExit(main())
