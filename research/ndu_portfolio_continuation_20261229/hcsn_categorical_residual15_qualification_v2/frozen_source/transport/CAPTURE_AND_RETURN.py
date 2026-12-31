"""One explicit second cohort; closed originals leave the invocation as a ZIP wire."""
import time
STARTED_NS = time.monotonic_ns()
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import argparse
import json
import os
import signal
from actions_io import Failure, bounded_read, pin, put, raw_json
from archive_wire import CAPTURE_ROOT, archive_originals, capture_contract, emit_archive
from completion_supervisor import become_subreaper, terminate_all
from route_support import check_clock, enforce, load_run, require
from LAUNCH_ONCE import main as launch_once

expired = False


def alarm(*unused):
    global expired
    expired = True
    raise TimeoutError("COHORT2_COMPLETE_INVOCATION_NINETY_SECONDS")


def remaining_alarm():
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL,
                    max(.001, 90 - (time.monotonic_ns() - STARTED_NS) / 1e9))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    parser.add_argument("--run-sha256", required=True)
    parser.add_argument("--authorization", required=True)
    parser.add_argument("--authorization-sha256", required=True)
    args = parser.parse_args()
    failure = Failure()
    saved_out = saved_err = out_fd = err_fd = None
    run = None
    inner_exit = None
    cleanup = None
    subreaper = False
    host_created = False
    try:
        enforce()
        remaining_alarm()
        run = load_run(args.run, args.run_sha256)
        capture_contract(run)
        auth_raw = bounded_read(args.authorization)
        require(pin(auth_raw)["sha256"] == args.authorization_sha256, "CAPTURE_AUTH_SHA")
        auth = json.loads(auth_raw)
        source_packet = auth.get("complete_source_packet_blob")
        require(type(source_packet) is str and len(source_packet) == 40
                and all(c in "0123456789abcdef" for c in source_packet),
                "IMMUTABLE_COMPLETE_SOURCE_PACKET_REQUIRED_BEFORE_SCIENCE")
        run["_source_packet_blob"] = source_packet
        require(not any(p.is_symlink() for p in CAPTURE_ROOT.parents), "HOST_PARENT_SYMLINK")
        CAPTURE_ROOT.mkdir(mode=0o700, exist_ok=False)
        host_created = True
        become_subreaper()
        subreaper = True
        saved_out, saved_err = os.dup(1), os.dup(2)
        out_fd = os.open(CAPTURE_ROOT / "stdout.log",
                         os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        err_fd = os.open(CAPTURE_ROOT / "stderr.log",
                         os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        os.dup2(out_fd, 1)
        os.dup2(err_fd, 2)
        check_clock(STARTED_NS, 3, expired)
        inner_exit = launch_once()
        require(type(inner_exit) is int and inner_exit == 0, "INNER_ZERO_EXIT")
    except BaseException as error:
        failure.remember("inner_launcher_or_capture_setup", error)
        if inner_exit is None:
            inner_exit = error.code if isinstance(error, SystemExit) and type(error.code) is int else 1
        failure.attempt("host_error_record", lambda: os.write(2, raw_json(failure.record())))
    finally:
        failure.attempt("outer_alarm_resume", remaining_alarm)
        failure.attempt("flush_host_stdout", sys.stdout.flush)
        failure.attempt("flush_host_stderr", sys.stderr.flush)
        if out_fd is not None:
            failure.attempt("fsync_host_stdout", lambda: os.fsync(out_fd))
        if err_fd is not None:
            failure.attempt("fsync_host_stderr", lambda: os.fsync(err_fd))
        if saved_out is not None:
            failure.attempt("restore_outer_stdout", lambda: os.dup2(saved_out, 1))
        if saved_err is not None:
            failure.attempt("restore_outer_stderr", lambda: os.dup2(saved_err, 2))
        for label, descriptor in (("out", out_fd), ("err", err_fd),
                                  ("saved_out", saved_out), ("saved_err", saved_err)):
            if descriptor is not None:
                failure.attempt("close_" + label, lambda fd=descriptor: os.close(fd))
        if subreaper:
            cleanup = failure.attempt("capture_final_echild", lambda: terminate_all([]))
    wire_complete = False

    def finish_capture():
        nonlocal wire_complete
        quiescent = bool(cleanup and cleanup["complete"])
        require(quiescent, "OUTER_ECHILD_REQUIRED")
        require(host_created and run is not None, "CAPTURE_INPUT_ROOTS_REQUIRED")
        gate = {"schema": "hepta.residual15.capture-gate.v1", "cohort": 2,
                "request_id": run["request_id"], "inner_launcher_exit_code": inner_exit,
                "complete_tree_quiescent": quiescent, "cleanup": cleanup,
                "failure": failure.record(), "prearchive_passed": failure.primary is None,
                "elapsed_seconds": (time.monotonic_ns() - STARTED_NS) / 1e9,
                "prior_observed_scientific_executions": 1,
                "maximum_scientific_executions_all_routes": 2}
        put(CAPTURE_ROOT, "CAPTURE_GATE.json", gate)
        artifact = archive_originals(run, inner_exit, gate)
        emit_archive(*artifact)
        wire_complete = True

    failure.attempt("capture_all_originals_and_emit", finish_capture)
    failure.attempt("complete_wire_required",
                    lambda: require(wire_complete, "FULL_ARCHIVE_WIRE_REQUIRED"))
    failure.attempt("postwire_deadline", lambda: check_clock(STARTED_NS, 90, expired))
    failure.attempt("alarm_disarm", lambda: signal.setitimer(signal.ITIMER_REAL, 0))
    failure.attempt("postdisarm_deadline", lambda: check_clock(STARTED_NS, 90, expired))
    if failure.primary is not None:
        failure.attempt("final_failure_wire",
                        lambda: os.write(2, b"RESIDUAL15_TRANSPORT_FAILURE " + raw_json(failure.record())))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
