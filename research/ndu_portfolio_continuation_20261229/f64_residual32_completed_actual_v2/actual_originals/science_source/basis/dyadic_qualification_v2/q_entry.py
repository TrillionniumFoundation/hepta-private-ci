"""Bounded entry; the phase deadline remains authoritative through final retention."""
import argparse
from pathlib import Path
import signal
import time
from .q_admission import configure_resources, resource_snapshot, source_admission, source_snapshot
from .q_contract import NORMAL_NAMES, PHASE_NS
from .q_io import Failure, Writer, require, safe_error
from .q_run import run


class QualificationDeadline(BaseException):
    """Global persistent deadline; never an expected per-candidate refusal."""


class Clock:
    def __init__(self):
        self.started_ns = time.monotonic_ns()
        self.deadline_ns = self.started_ns + PHASE_NS
        self.expired = False
        self.previous_handler = None

    def checkpoint(self):
        if self.expired or time.monotonic_ns() >= self.deadline_ns:
            self.expired = True
            raise QualificationDeadline("DYADIC_QUALIFICATION_PHASE_DEADLINE")

    def alarm(self, signum, frame):
        self.expired = True
        raise QualificationDeadline("DYADIC_QUALIFICATION_PHASE_DEADLINE")

    def arm(self):
        self.previous_handler = signal.signal(signal.SIGALRM, self.alarm)
        signal.setitimer(signal.ITIMER_REAL, PHASE_NS / 1_000_000_000)
        self.checkpoint()

    def disarm(self):
        signal.setitimer(signal.ITIMER_REAL, 0)
        if self.previous_handler is not None:
            signal.signal(signal.SIGALRM, self.previous_handler)


def main(argv=None):
    clock, failure = Clock(), Failure()
    writer = None
    root = freeze = before = summary = None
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
        resources = configure_resources()
        writer.write("RESOURCE_BEFORE.json", resources)
        freeze, before = source_admission(root, Path(args.source_freeze),
                                          args.source_freeze_sha256, clock.checkpoint)
        writer.write("SOURCE_BEFORE.json", {"source_freeze_sha256": args.source_freeze_sha256,
                                            "files": before})
        summary = run(root, freeze, writer, clock.checkpoint)
        after = source_snapshot(root, freeze, clock.checkpoint)
        writer.write("SOURCE_AFTER.json", {"files": after, "unchanged": after == before})
        require(after == before, "SOURCE_BEFORE_AFTER_MISMATCH")
        writer.write("RESOURCE_AFTER.json", resource_snapshot())
        clock.checkpoint()
        writer.write("TERMINAL_GATE.json", {
            "status_before_final_flush": summary["status"],
            "candidate_calls": summary["candidate_calls"],
            "backend_validate_calls": summary["backend_validate_calls"],
            "directional_moments_calls": 0,
            "phase_started_ns": clock.started_ns, "phase_deadline_ns": clock.deadline_ns,
            "observed_elapsed_ns": time.monotonic_ns() - clock.started_ns,
            "persistent_expired": clock.expired, "final_acceptance_requires_exit_zero": True,
            "requires_complete_manifest_and_no_failure_file": True})
        writer.write("ENTRY_RECEIPT.json", {
            "status_before_final_flush": summary["status"], "primary_error": None,
            "phase_ns_cap": PHASE_NS, "observed_elapsed_ns": time.monotonic_ns() - clock.started_ns,
            "scientific_passed_before_final_flush": summary["scientific_passed"],
            "final_acceptance_requires_exit_zero": True})
        manifest_pin = writer.manifest(summary["status"])
        require(tuple(r["path"] for r in writer.inventory()) == NORMAL_NAMES, "NORMAL_OUTPUT_SET")
        clock.checkpoint()
        print("DYADIC_QUALIFICATION " + summary["status"] + " " + manifest_pin["sha256"], flush=True)
        clock.checkpoint()
        exit_code = 0 if summary["scientific_passed"] else 2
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
        failure.attempt("failure_record", lambda: writer.write("FAILURE.json", {
            "schema": "hepta.dyadic-qualification.failure.v2",
            "primary": safe_error(failure.error), "secondary": list(failure.secondary),
            "persistent_expired": clock.expired, "scientific_passed": False,
            "candidate_or_backend_retry": False, "partial_originals_retained": True,
            "final_acceptance_requires_exit_zero": True}, emergency=True))
    failure.reraise()
    return exit_code
