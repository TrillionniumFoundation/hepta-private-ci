"""Enter the exact qualification once; its own Clock exclusively owns SIGALRM."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import argparse
import os
import runpy
import signal
import time
from actions_io import Failure, put
from route_support import (ACTUAL, check_clock, enforce, load_run, require,
                           resources, source_snapshot)

parser = argparse.ArgumentParser()
parser.add_argument("--run", required=True)
parser.add_argument("--run-sha256", required=True)
args = parser.parse_args()
failure = Failure()
entered = returned = False
science_started_ns = None
try:
    enforce(science=True)
    started = int(os.environ["NDU_MULTIMODAL20_STARTED_NS"])
    require(os.getppid() == int(os.environ["NDU_MULTIMODAL20_PARENT_PID"]), "CHILD_PARENT")
    check_clock(started, 5)
    run = load_run(args.run, args.run_sha256)
    snapshot = source_snapshot(run)
    require(signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0),
            "SCIENTIFIC_CLOCK_REQUIRES_NO_PREEXISTING_ALARM")
    put(ACTUAL, "CHILD_ENTRY_GATE.json", {
        "passed": True, "scientific_entry_not_yet_invoked": True,
        "source": snapshot, "resources": resources(),
        "entry": run["science_argv"], "outer_started_ns": started,
        "scientific_clock_owner": "frozen q_clock.Clock",
        "phase_seconds": 240, "cleanup_absolute_seconds": 270})
    check_clock(started, 5)
    sys.argv = list(run["science_argv"])
    sys.path.insert(0, str(Path(sys.argv[0]).parent))
    science_started_ns = time.monotonic_ns()
    entered = True
    try:
        runpy.run_path(sys.argv[0], run_name="__main__")
    except SystemExit as exit_record:
        if exit_record.code is not None and (type(exit_record.code) is not int or exit_record.code != 0):
            raise
    check_clock(started, 270)
    require(signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0), "SCIENCE_DISARMED")
    returned = True
except BaseException as error:
    failure.remember("scientific_entry", error)
finally:
    if science_started_ns is not None:
        failure.attempt("scientific_post_return_clock", lambda: check_clock(started, 270))
    failure.attempt("scientific_alarm_disarm", lambda: signal.setitimer(signal.ITIMER_REAL, 0))
    if science_started_ns is not None:
        failure.attempt("scientific_post_disarm_clock", lambda: check_clock(started, 270))
    failure.attempt("child_exit_receipt", lambda: put(ACTUAL, "CHILD_EXIT_RECEIPT.json", {
        "passed": failure.primary is None and returned, "failure": failure.record(),
        "resources": resources(), "scientific_entry_entered": entered,
        "scientific_entry_returned": returned,
        "scientific_entry_elapsed_ns": None if science_started_ns is None else time.monotonic_ns() - science_started_ns,
        "scientific_clock_owner": "frozen q_clock.Clock",
        "phase_seconds": 240, "cleanup_absolute_seconds": 270}))
failure.raise_first()
