"""Local route of the reviewed single metadata/science driver; no retry."""
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time

import completion_supervisor as supervisor
from actions_metadata import OUTPUTS, collect_metadata, prepare_metadata, stage_snapshot
from actions_io import (Failure, bounded_read, identity, inventory, manifest,
                        put, verify_science_manifest)


def _run_once(failure, run, source_root, output, stage_before, transport_before,
              admission, started, clock, check_clock, source_snapshot):
    science = output / "science"
    here = Path(__file__).resolve(strict=True).parent
    source_before = source_after = transport_after = supervision = science_inventory = None
    metadata_state = {"launch_attempted": False, "process_created": False,
                      "scientific_calls": 0, "passed": False, "complete_tree_quiescent": False}
    metadata_after = None
    combined_tree_seconds = None
    scientific_report = None
    scientific_started = False
    launch_attempted = False
    subreaper = quiescent = scientific_passed = numerical_passed = False
    tree_seconds = None

    def retain(name, value):
        try:
            return put(output, name, value)
        except BaseException as error:
            failure.remember("retain:" + name, error)
            return None

    try:
        check_clock()
        supervisor.become_subreaper()
        subreaper = True
        prepare_metadata(run, source_root, output, stage_before, metadata_state,
                         check_clock, clock["deadline"])
        quiescent = metadata_state["complete_tree_quiescent"]
        source_before = source_snapshot(source_root, run["science"], True)
        environment = {
            "python": platform.python_version(), "executable": sys.executable,
            "platform": sys.platform, "pid": os.getpid(), "ppid": os.getppid(),
            "affinity": sorted(os.sched_getaffinity(0)),
            "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
            "rlimit_fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "rlimit_cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "aggregate_cgroup_memory_verified": False,
            "aggregate_cgroup_memory_bytes": None,
            "limits_scope": "dedicated local Python transport and scientific descendants; outer supervision measured separately",
        }
        preflight = {
            "schema": "hepta.belief28.actions-preflight.v1", "request_id": run["request_id"],
            "admission": admission, "environment": environment,
            "source_before": source_before, "transport_before": transport_before,
            "portable_stage_before": stage_before, "metadata_freezer": metadata_state,
            "candidate_imports": 0, "fixture_constructions": 0, "update_calls": 0,
            "source_package_scope": run["science"]["scope"],
            "historical_basis_references": run["historical_basis_references"],
            "full_old_package_recovered": False,
        }
        if retain("PREFLIGHT.json", preflight) is None:
            failure.raise_first()
        remaining = clock["deadline"] - time.monotonic()
        if remaining < 72:
            raise TimeoutError("INSUFFICIENT_REMAINING_JOB_BUDGET_BEFORE_SCIENCE")
        tree_remaining = 90.0 - (time.monotonic() - metadata_state["combined_tree_started_monotonic"])
        child_deadline = min(84.0, remaining - 7.0, tree_remaining - 5.0)
        if child_deadline < 65:
            raise TimeoutError("INSUFFICIENT_COMBINED_TREE_BUDGET_BEFORE_SCIENCE")
        declaration = run["science"]
        command = {
            "schema": "hepta.completion-supervisor-command.v1",
            "argv": [sys.executable, "-I", "-B", str(here / "actions_child.py"),
                     "--entry", str(source_root / declaration["entry"]),
                     "--freeze", str(source_root / declaration["freeze_path"]),
                     "--freeze-sha256", declaration["freeze"]["sha256"],
                     "--output", str(science)],
            "stdout": str(output / "science.stdout.log"),
            "stderr": str(output / "science.stderr.log"),
            "deadline_seconds": child_deadline,
        }
        command["launch_intent"] = {
            "request_id": run["request_id"], "maximum_attempts": 1,
            "scientific_started": None, "elapsed_job_seconds": time.monotonic() - started,
            "combined_metadata_science_tree_max_seconds": 90,
            "supervisor_wait_seconds": child_deadline, "cleanup_max_seconds": 5}
        if retain("SUPERVISOR_COMMAND.json", command) is None:
            failure.raise_first()
        check_clock()
        launch_attempted = True
        scientific_started = None
        quiescent = False
        tree_began = time.monotonic()
        supervision = supervisor.supervise(command)
        tree_seconds = time.monotonic() - tree_began
        combined_tree_seconds = time.monotonic() - metadata_state["combined_tree_started_monotonic"]
        quiescent = supervision.get("complete_tree_quiescent") is True
        leader = supervision.get("scientific_leader_pid")
        if type(leader) is int and leader > 0:
            scientific_started = True
        retain("SUPERVISOR_RECEIPT.json", supervision)
        if (not quiescent or supervision.get("passed") is not True
                or supervision.get("scientific_exit_code") != 0):
            raise RuntimeError("ORIGINAL_SCIENTIFIC_SUPERVISION_FAILED")
        if tree_seconds > 90 or combined_tree_seconds > 90:
            raise TimeoutError("INCLUSIVE_TREE_90_SECONDS")
        check_clock()
    except BaseException as error:
        failure.remember("metadata_or_scientific_phase", error)
    finally:
        if not launch_attempted and metadata_state.get("complete_tree_quiescent") is True:
            quiescent = True
        if subreaper and not quiescent:
            rows = []
            try:
                recovery = supervisor.terminate_all(rows, seconds=max(
                    0.001, min(5.0, clock["deadline"] - time.monotonic())))
                quiescent = recovery.get("complete") is True
                retain("CLEANUP_RECOVERY.json", {"cleanup": recovery, "reaped": rows,
                    "original_supervision_replaced": False})
            except BaseException as error:
                failure.remember("mandatory_tree_cleanup", error)
        if "combined_tree_started_monotonic" in metadata_state:
            combined_tree_seconds = time.monotonic() - metadata_state["combined_tree_started_monotonic"]
            if combined_tree_seconds > 90:
                try:
                    raise TimeoutError("INCLUSIVE_METADATA_AND_SCIENCE_TREE_90_SECONDS")
                except BaseException as error:
                    failure.remember("combined_tree_deadline", error)

    if quiescent:
        try:
            collect_metadata(source_root, output, metadata_state)
            if stage_snapshot(source_root, run["metadata_stage"], False) != stage_before:
                raise ValueError("ORIGINAL_PORTABLE_STAGE_CHANGED")
            if metadata_state.get("generated_originals_before_science") is not None:
                metadata_after = {name: identity(source_root / name) for name in OUTPUTS}
                if metadata_after != metadata_state["generated_originals_before_science"]:
                    raise ValueError("ORIGINAL_METADATA_CHANGED")
        except BaseException as error:
            failure.remember("retain_original_metadata", error)
        try:
            if source_before is not None:
                source_after = source_snapshot(source_root, run["science"], False)
                before_without_ast = {k: v for k, v in source_before.items() if k != "static_imports"}
                if source_after != before_without_ast:
                    raise ValueError("SOURCE_CHANGED_AFTER_SCIENCE")
            transport_after = {name: identity(here / name) for name in transport_before}
            if transport_after != transport_before:
                raise ValueError("TRANSPORT_CHANGED_AFTER_SCIENCE")
            check_clock()
        except BaseException as error:
            failure.remember("original_identity_after", error)
        try:
            if science.exists():
                science_rows, science_bytes = inventory(science)
                allowed = set(run["science_output_paths"])
                observed = {row["path"] for row in science_rows}
                if observed - allowed:
                    raise ValueError("UNDECLARED_SCIENTIFIC_OUTPUT_NAMES")
                if (supervision is not None and supervision.get("scientific_exit_code") == 0
                        and observed != set(run["science_success_paths"])):
                    raise ValueError("EXACT_SUCCESS_WRITER_SET")
                science_inventory = {"files": len(science_rows), "bytes": science_bytes,
                                     "identities": science_rows}
            if science.exists() and (science / "QUALIFICATION.json").is_file():
                scientific_report = json.loads(bounded_read(science / "QUALIFICATION.json"))
                numerical_passed = scientific_report.get("passed") is True
            if supervision is not None and supervision.get("scientific_exit_code") == 0:
                result = scientific_report["result"]
                if (not numerical_passed or result.get("passed") is not True
                        or result.get("case_count") != 28 or result.get("update_calls") != 28
                        or result.get("functional_or_contract_results") != 8
                        or result.get("expected_rejections") != 20
                        or result.get("independent_integer_cases") != 8
                        or result.get("model_calls") != 0 or result.get("native_calls") != 0
                        or result.get("numerical_root_calls") != 0):
                    raise ValueError("ORIGINAL_28_8_20_GATES")
                terminal = json.loads(bounded_read(science / "TERMINAL_GATE.json"))
                if (scientific_report.get("schema") != "hepta.finite-belief.qualification-run.v2"
                        or terminal.get("schema") != "hepta.finite-belief.terminal-retention-gate.v2"
                        or terminal.get("passed") is not True
                        or terminal.get("deadline_expired") is not False
                        or terminal.get("primary") is not None
                        or terminal.get("qualification") != {
                            "relative_path": "QUALIFICATION.json",
                            **identity(science / "QUALIFICATION.json")}):
                    raise ValueError("ORIGINAL_V2_TERMINAL_GATE")
                science_inventory["terminal_gate"] = identity(science / "TERMINAL_GATE.json")
                verified_manifest = verify_science_manifest(science)
                science_inventory["verified_manifest"] = verified_manifest
                scientific_passed = supervision.get("passed") is True and failure.primary is None
            check_clock()
        except BaseException as error:
            failure.remember("read_original_results", error)
    else:
        try:
            raise RuntimeError("NO_KERNEL_ECHILD_PROOF_NO_ARTIFACT_COLLECTION")
        except BaseException as error:
            failure.remember("quiescence_gate", error)


    receipt = {
        "schema": "hepta.belief28.actions-run-receipt.v1",
        "request_id": run["request_id"], "admission": admission,
        "scientific_launch_attempted": launch_attempted,
        "scientific_process_created": scientific_started,
        "maximum_scientific_attempts": 1,
        "numerical_passed_in_original_report": numerical_passed,
        "scientific_passed": scientific_passed,
        "complete_tree_quiescent": quiescent,
        "tree_seconds_including_cleanup_observed": tree_seconds,
        "combined_metadata_science_tree_seconds": combined_tree_seconds,
        "portable_stage_before": stage_before, "metadata_freezer": metadata_state,
        "original_metadata_after": metadata_after,
        "source_after": source_after, "transport_after": transport_after,
        "scientific_inventory": science_inventory,
        "elapsed_before_receipt": time.monotonic() - started,
        "whole_local_job_seconds_requires_outer_readback": True,
        "aggregate_memory_verified": False, "old_unknown_jobs_touched": False,
        "passed_before_delivery": failure.primary is None and scientific_passed and quiescent,
        "authoritative_exit_and_artifact_readback_required": True, **failure.record(),
    }
    retain("RUN_RECEIPT.json", receipt)
    if quiescent:
        retain("UPLOAD_READY.json", {
            "schema": "hepta.belief28.actions-upload-ready.v1",
            "complete_tree_quiescent": True, "scientific_passed": scientific_passed,
            "transport_success_not_implied": True,
            "raw_originals_and_partial_files_must_not_be_rewritten": True,
        })
        try:
            manifest(output, failure, scientific_passed, quiescent, started)
            rows, total = inventory(output)
            if len(rows) > 128 or total > 33554432:
                raise ValueError("FINAL_INCLUSIVE_OUTPUT_CAP")
            check_clock()
        except BaseException as error:
            failure.remember("delivery_or_capacity", error)
            retain("TRANSPORT_FAILURE.json", {
                "original_delivery_not_rewritten": True, **failure.record()})
    try:
        print(json.dumps({"request_id": run["request_id"],
            "scientific_started": scientific_started, "scientific_passed": scientific_passed,
            "complete_tree_quiescent": quiescent,
            "transport_passed_before_final_exit": failure.primary is None,
            "final_zero_exit_and_original_readback_required": True},
            sort_keys=True, allow_nan=False), flush=True)
        check_clock()
    except BaseException as error:
        failure.remember("post_flush_terminal_gate", error)
        if quiescent:
            retain("TRANSPORT_TERMINAL_FAILURE.json", failure.record())
    failure.raise_first()


def run_once(run, source_root, output, stage_before, transport_before,
             admission, started, clock, check_clock, source_snapshot):
    failure = Failure()
    try:
        _run_once(failure, run, source_root, output, stage_before, transport_before,
                  admission, started, clock, check_clock, source_snapshot)
    except BaseException as error:
        if error is not failure.primary:
            failure.remember("outer_transport_preserves_first", error)
    failure.raise_first()
