"""One flat-module qualification entry; no candidate import during admission."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import argparse
import os
import runpy
from actions_io import Failure, put
from route_support import (ACTUAL, BASE, check_clock, enforce, load_run, require,
                           resources, source_snapshot)

parser = argparse.ArgumentParser()
parser.add_argument("--run", required=True)
parser.add_argument("--run-sha256", required=True)
args = parser.parse_args()
failure = Failure()
run = None
try:
    enforce()
    started = int(os.environ["NDU_RESIDUAL_STARTED_NS"])
    require(os.getppid() == int(os.environ["NDU_RESIDUAL_PARENT_PID"]), "CHILD_PARENT")
    check_clock(started, 12)
    run = load_run(args.run, args.run_sha256)
    snapshot = source_snapshot(run)
    put(ACTUAL, "CHILD_ENTRY_GATE.json", {
        "passed": True, "scientific_entry_not_yet_invoked": True,
        "source": snapshot, "resources": resources(),
        "entry": run["science_argv"], "outer_started_ns": started})
    check_clock(started, 12)
    sys.path.insert(0, str(BASE / "source"))
    sys.argv = list(run["science_argv"])
    runpy.run_path(sys.argv[0], run_name="__main__")
except BaseException as error:
    failure.remember("scientific_entry", error)
finally:
    # The full operation, including diagnostic reads, is protected.
    failure.attempt("child_exit_receipt", lambda: put(ACTUAL, "CHILD_EXIT_RECEIPT.json", {
        "passed": failure.primary is None, "failure": failure.record(),
        "resources": resources(), "scientific_entry_returned": failure.primary is None}))
failure.raise_first()
