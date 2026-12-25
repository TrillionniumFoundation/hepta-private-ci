"""One normal owned transaction child; retain every partial result and real wait."""
import time
STARTED = time.monotonic_ns()
DEADLINE = time.monotonic() + 2350
from hashlib import sha256
from pathlib import Path
import json
import os
import sys
import traceback

ROOT = Path("/home/qian-qi/.cache/ndu-hia-mixed96-model-snapshot-source-282018167c22-v1")
OUT = ROOT / "run_v1"
DISK_LIMIT = 64 * 1024 ** 2


def error_value(error):
    return {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}


def inventory(deadline):
    from byte_inputs import file_identity, check_time, require
    files, total = {}, 0
    for directory, dirs, names in os.walk(OUT, followlinks=False):
        check_time(deadline)
        require(not any((Path(directory) / n).is_symlink() for n in dirs), "output_directory_link")
        for name in sorted(names):
            path = Path(directory) / name
            pin = file_identity(path, deadline)
            files[path.relative_to(OUT).as_posix()] = pin
            total += pin["bytes"]
            require(len(files) <= 2048 and total <= DISK_LIMIT, "output_inventory_bound")
    return {"files": files, "bytes": total, "count": len(files),
            "excludes": ["OUTPUT_MANIFEST.json", "RESULT.json"],
            "scope": "complete pre-result inventory; final two metadata bytes reported separately"}


def main():
    first = None
    cleanup = []
    context = actual_child = child = after = manifest = None
    if len(sys.argv) != 3:
        raise ValueError("source binding SHA and actual publication receipt SHA required")
    if ROOT.resolve(strict=True) != ROOT or OUT.exists() or OUT.is_symlink():
        raise ValueError("fresh canonical run root required; never replay this request")
    OUT.mkdir(mode=0o700)
    (OUT / "logs").mkdir(mode=0o700)
    (OUT / "tmp").mkdir(mode=0o700)
    sys.path.insert(0, str(ROOT / "source_v1"))
    from snapshot_inputs import enter, finish_inputs, need, clock, TREE
    def failure(error):
        nonlocal first
        value = error_value(error)
        if first is None:
            first = value
        else:
            cleanup.append(value)
    def write(name, value):
        from byte_inputs import write_json
        write_json(OUT / name, value)
    try:
        context = enter(sys.argv[1], sys.argv[2], DEADLINE)
        from byte_inputs import write_json, file_identity
        from owned_command import run
        write("PREFLIGHT.json", {
            "source_binding_sha256": sys.argv[1], "publication_receipt_sha256": sys.argv[2],
            "source_commit": context["publication"]["source_commit"],
            "old_closed_state_files": len(context["state_pins"]),
            "whole_tree_files": len(context["parent"]["before"]),
            "source_identity_before": context["binding"]["files"],
            "original_state_before": context["old_state"],
            "child_wall_seconds": 2300, "outer_wall_seconds": 2350,
            "provider_wall_seconds": 2400, "memory_bytes": 1073741824,
            "retained_output_bytes": DISK_LIMIT, "sampled_disk_limit": True,
            "model_forward_calls_planned": 0, "native_word_calls_planned": 192,
            "fresh_admission_native_calls_planned": 2, "total_native_calls_planned": 194,
            "fresh_reference_cases_planned": 2, "fresh_builds_planned": 2,
            "fresh_solver_queries_planned": 5, "transaction_wall_seconds": 1970})
        need(DEADLINE - time.monotonic() >= 2320, "full_child_budget_after_preflight")
        command = ["/usr/bin/python3.14", "-I", "-S", "-B",
                   str(ROOT / "source_v1/snapshot_worker.py"), sys.argv[1], sys.argv[2]]
        env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8", "TMPDIR": str(OUT / "tmp")}
        returned = run(command, TREE, env, OUT / "logs", "transaction",
                       min(DEADLINE - 20, time.monotonic() + 2310),
                       4 * 1024 ** 2, disk_root=OUT, disk_limit=DISK_LIMIT,
                       stderr_limit=4 * 1024 ** 2)
        actual_child = returned["receipt"]
        pin = file_identity(OUT / "transaction/RESULT.json", DEADLINE, 4 * 1024 ** 2)
        raw = (OUT / "transaction/RESULT.json").read_bytes()
        need(len(raw) == pin["bytes"] and sha256(raw).hexdigest() == pin["sha256"],
             "complete_child_result")
        child = json.loads(raw)
        need(actual_child["passed"] is True and actual_child["returncode"] == 0
             and actual_child["wait_returned"] is True and actual_child["waitpid_ECHILD"] is True
             and actual_child["process_group_absent"] is True
             and all(actual_child["eof"].values()), "actual_owned_child_terminal")
        need(child["passed"] is True and child["transaction_complete"] is True
             and child["native_calls"] == 192 and child["admission_native_calls"] == 2
             and child["total_native_calls"] == 194 and child["lease_released"] is True
             and child["word_slots_per_direction"] == 96 and child["other_roles_unchanged"] == 19
             and child["service_closed"] is True and child["model_owner_closed"] is True
             and child["model_forward_calls"] == 0 and child["registered_Linear_MACs"] == 0
             and child["first_error"] is None and child["cleanup_errors"] == []
             and len(child["checks"]) == 13 and all(child["checks"].values()),
             "complete_real_model_copy_transaction")
        child = {"path": "transaction/RESULT.json", **pin, "summary": child}
    except BaseException as error:
        failure(error)
    finally:
        if actual_child is None and (OUT / "logs/transaction.receipt.json").is_file():
            try:
                raw = (OUT / "logs/transaction.receipt.json").read_bytes()
                need(len(raw) <= 65536, "command_receipt_bound")
                actual_child = json.loads(raw)
            except BaseException as error:
                failure(error)
        if context is not None:
            try:
                after = finish_inputs(context, sys.argv[1], DEADLINE)
            except BaseException as error:
                failure(error)
        try:
            manifest = inventory(DEADLINE)
            write("OUTPUT_MANIFEST.json", manifest)
        except BaseException as error:
            failure(error)
        result = {"schema": "ndu.hia.mixed96-model-copy-owned-run.v1",
            "passed": first is None and child is not None and after is not None and manifest is not None,
            "source_binding_sha256": sys.argv[1], "publication_receipt_sha256": sys.argv[2],
            "first_error": first, "cleanup_errors": cleanup, "actual_child": actual_child,
            "child": child, "after_inputs": after,
            "complete_pre_result_output": None if manifest is None else {
                "files": manifest["count"], "bytes": manifest["bytes"],
                "manifest_bytes": (OUT / "OUTPUT_MANIFEST.json").stat().st_size,
                "manifest_sha256": sha256((OUT / "OUTPUT_MANIFEST.json").read_bytes()).hexdigest()},
            "elapsed_ns_before_final_result": time.monotonic_ns() - STARTED,
            "model_calls": 0, "Linear_MACs": 0,
            "scientific_quality_adopted": False, "production_applied": False,
            "installed_runtime_changed": False, "hardware_or_batch_CAS": False,
            "cost_scope": "fresh 2 builds, 5 SMT queries, 2 reference + 2 Native cases; then 192 reserved lease calls; zero model calls"}
        try:
            write("RESULT.json", result)
        except BaseException as error:
            failure(error)
        if first is not None or result["passed"] is not True:
            print(json.dumps({"passed": False, "first_error": first}), flush=True)
            return 1
    clock(DEADLINE)
    final_count = final_bytes = 0
    for path in OUT.rglob("*"):
        clock(DEADLINE)
        if path.is_file():
            final_count += 1
            final_bytes += path.stat().st_size
    need(final_count <= 2048 and final_bytes <= DISK_LIMIT,
         f"final_output_bounds:files={final_count},bytes={final_bytes}")
    print(json.dumps({"passed": True, "native_word_calls": 192, "total_native_calls": 194, "model_calls": 0,
          "restored_roles": 21, "final_count": final_count,
          "output_bytes_including_final_metadata": final_bytes,
          "elapsed_ns_through_result": time.monotonic_ns() - STARTED}), flush=True)
    clock(DEADLINE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
