"""Single science entry; first error and phase deadline cover final retention."""
import argparse
from pathlib import Path
import time
from .q_admission import configure_resources, resource_snapshot, source_admission, source_snapshot
from .q_clock import Clock
from .q_contract import NORMAL_NAMES, PHASE_NS, TREE_SECONDS, OUTER_SECONDS
from .q_io import Failure, Writer, require
from .q_run import run


def main(argv=None):
    clock, failure = Clock(), Failure()
    writer = root = freeze = before = summary = None
    live = {"attempted_calls": 0, "returned_calls": 0, "exception_calls": 0,
            "fixture_factory_calls": 0, "fixture_factory_completed": 0,
            "input_snapshot_calls": 0, "input_snapshot_completed": 0,
            "completed_cases": [], "active_case": None,
            "active_observation": None, "reader_progress": None}
    exit_code = 1
    try:
        clock.arm()
        parser = argparse.ArgumentParser()
        parser.add_argument("--source-root", required=True)
        parser.add_argument("--source-freeze", required=True)
        parser.add_argument("--source-freeze-sha256", required=True)
        parser.add_argument("--output", required=True)
        args = parser.parse_args(argv)
        root, output = Path(args.source_root), Path(args.output)
        require(output.is_absolute() and output.parent.is_dir() and not output.exists(),
                "FRESH_OUTPUT_REQUIRED")
        require(output.resolve() == output and not output.is_relative_to(root.resolve()),
                "OUTPUT_SOURCE_SEPARATION")
        writer = Writer(output, clock.checkpoint)
        writer.write("RESOURCE_BEFORE.json", configure_resources())
        freeze, before = source_admission(root, Path(args.source_freeze),
                                          args.source_freeze_sha256, clock.checkpoint)
        writer.write("SOURCE_BEFORE.json", {"source_freeze_sha256": args.source_freeze_sha256,
                                            "files": before})
        summary = run(root, freeze, before, writer, clock.checkpoint, live)
        after = source_snapshot(root, freeze, clock.checkpoint)
        writer.write("SOURCE_AFTER.json", {"files": after, "unchanged": after == before})
        require(after == before, "SOURCE_BEFORE_AFTER_MISMATCH")
        writer.write("RESOURCE_AFTER.json", resource_snapshot())
        clock.checkpoint()
        writer.write("TERMINAL_GATE.json", {
            "status_before_final_flush": summary["status"],
            "candidate_calls": summary["candidate_calls"],
            "actual_attempts": summary["actual_attempts"],
            "phase_started_ns": clock.started_ns, "phase_deadline_ns": clock.deadline_ns,
            "observed_elapsed_ns": time.monotonic_ns() - clock.started_ns,
            "persistent_expired": clock.expired, "final_acceptance_requires_exit_zero": True,
            "requires_complete_manifest_and_no_failure_file": True,
            "process_tree_quiescence": None, "ECHILD_authority": "external supervisor only"})
        writer.write("ENTRY_RECEIPT.json", {
            "status_before_final_flush": summary["status"], "primary_error": None,
            "phase_ns_cap": PHASE_NS, "tree_seconds_cap": TREE_SECONDS,
            "outer_seconds_cap": OUTER_SECONDS,
            "observed_elapsed_ns": time.monotonic_ns() - clock.started_ns,
            "scientific_passed_before_final_flush": summary["scientific_passed"],
            "aggregate_memory_verified": False, "final_acceptance_requires_exit_zero": True})
        manifest_pin = writer.manifest(summary["status"])
        require(tuple(r["path"] for r in writer.inventory()) == NORMAL_NAMES, "NORMAL_153_OUTPUTS")
        clock.checkpoint()
        print("F64_RESIDUAL_QUALIFICATION " + summary["status"] + " " + manifest_pin["sha256"], flush=True)
        clock.checkpoint()
        exit_code = 0
    except BaseException as exc:
        failure.remember(exc, "qualification")
    failure.attempt("disarm_phase_alarm", clock.disarm)
    if failure.error is None:
        failure.attempt("post_disarm_monotonic_gate", clock.checkpoint)
    if failure.error is not None and writer is not None:
        if root is not None and freeze is not None and before is not None:
            def source_after_failure():
                if not (writer.root / "SOURCE_AFTER.json").exists():
                    writer.write("SOURCE_AFTER.json", {
                        "files": source_snapshot(root, freeze, lambda: None),
                        "phase": "failure_diagnostic_no_success_claim"}, emergency=True)
            failure.attempt("source_after_failure", source_after_failure)
        def resource_after_failure():
            if not (writer.root / "RESOURCE_AFTER.json").exists():
                writer.write("RESOURCE_AFTER.json", resource_snapshot(), emergency=True)
        failure.attempt("resource_after_failure", resource_after_failure)
        failure.attempt("partial_record", lambda: writer.write("PARTIAL.json", {
            "live": live, "not_completed": [name for name in NORMAL_NAMES
                if name.startswith("cases/") and name.split("/")[1] not in live["completed_cases"]],
            "no_retry": True, "scientific_passed": False}, emergency=True))
        failure.attempt("failure_record", lambda: writer.write("FAILURE.json", {
            "schema": "hepta.f64-residual-qualification.failure.v1",
            **failure.report(), "persistent_expired": clock.expired,
            "scientific_passed": False, "candidate_retry": False,
            "partial_originals_retained": True, "final_acceptance_requires_exit_zero": True}, emergency=True))
        failure.attempt("failure_manifest", lambda: writer.manifest("FAILED_PARTIAL", emergency=True))
    failure.reraise()
    return exit_code
