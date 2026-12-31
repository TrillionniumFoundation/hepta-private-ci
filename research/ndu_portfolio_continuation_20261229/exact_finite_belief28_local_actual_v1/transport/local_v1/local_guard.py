"""One local metadata/science execution under the original portable contracts."""
import math
from pathlib import Path
import signal
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve(strict=True).parent))
from local_common import (absolute, arguments, load_binding, resources,
                          source_snapshot, transport_snapshot)


def main():
    args = arguments(child=True)
    started = args.started
    if not math.isfinite(started) or not 0 <= time.monotonic() - started < 108:
        raise ValueError("LOCAL_OUTER_CLOCK")
    run, admission = load_binding(args)
    resources(run)
    transport_before = transport_snapshot(run, parse=True)
    state = {"expired": False, "deadline": started + 108}

    def check_clock():
        if state["expired"] or time.monotonic() >= state["deadline"]:
            state["expired"] = True
            raise TimeoutError("LOCAL_RETENTION_DEADLINE")

    def alarm(signum, frame):
        state["expired"] = True
        raise TimeoutError("LOCAL_RETENTION_DEADLINE")

    primary = tb = None
    try:
        signal.signal(signal.SIGALRM, alarm)
        signal.setitimer(signal.ITIMER_REAL, max(0.000001, state["deadline"] - time.monotonic()))
        from actions_metadata import stage_snapshot
        from local_driver import run_once
        source_root = absolute(run["science"]["source_root"])
        before = stage_snapshot(source_root, run["metadata_stage"], True)
        actual = absolute(run["actual_root"])
        if {p.name for p in actual.iterdir()} != {"guard.stdout.log", "guard.stderr.log"}:
            raise ValueError("FRESH_LOCAL_OUTER_FILES")
        output = actual / "results"
        output.mkdir(mode=0o700, exist_ok=False)
        check_clock()
        run_once(run, source_root, output, before, transport_before,
                 admission, started, state, check_clock, source_snapshot)
        check_clock()
    except BaseException as error:
        primary, tb = error, error.__traceback__
    finally:
        try:
            signal.setitimer(signal.ITIMER_REAL, 0)
            check_clock()
        except BaseException as error:
            if primary is None:
                primary, tb = error, error.__traceback__
    if primary is not None:
        raise primary.with_traceback(tb)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
