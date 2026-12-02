"""Zero-model checks for the bounded cleanup and original-dispatch interval revision."""
import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import time

START = time.monotonic()
CHECKS = []

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def save(path, obj):
    raw = (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    assert path.read_bytes() == raw

def module(name, raw, path):
    result = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader=None))
    result.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), result.__dict__)
    return result

def accept(name, fn):
    value = fn()
    CHECKS.append({"name": name, "result": "accepted"})
    return value

def reject(name, fn):
    try:
        fn()
    except (ValueError, RuntimeError, TimeoutError) as exc:
        CHECKS.append({"name": name, "result": "rejected", "type": type(exc).__name__})
    else:
        raise AssertionError("invalid fixture accepted: "+name)

def cleanup_checks(driver):
    original_kill, original_start = driver.os.killpg, driver.START_WALL
    signals = []
    driver.os.killpg = lambda pid, sig: signals.append((pid, int(sig)))
    class Child:
        pid = 123456
        def __init__(self, stuck=False):
            self.stuck = stuck
            self.waits = []
        def wait(self, timeout):
            self.waits.append(timeout)
            assert 0 < timeout <= 5.0
            if self.stuck:
                raise driver.subprocess.TimeoutExpired("synthetic child; no process exists", timeout)
            return -9
    try:
        driver.START_WALL = time.monotonic()
        row, child = {}, Child()
        accept("one_bounded_successful_reap", lambda: driver.stop_child_bounded(child, row))
        assert row["returned"] is True and row["returncode"] == -9 and row["termination_unresolved"] is False
        assert len(signals) == 1 and len(child.waits) == 1
        driver.START_WALL = time.monotonic() - 557.5
        row, child = {}, Child()
        accept("cleanup_respects_smaller_whole_job_remainder", lambda: driver.stop_child_bounded(child, row))
        assert 0 < child.waits[0] <= 2.5
        driver.START_WALL = time.monotonic()
        row, child = {}, Child(stuck=True)
        reject("unreaped_child_is_explicit_unresolved", lambda: driver.stop_child_bounded(child, row))
        assert row["termination_unresolved"] is True and row["returned"] is False
        before = len(signals)
        reject("uncertain_termination_is_never_repeated", lambda: driver.stop_child_bounded(child, row))
        assert len(signals) == before and len(child.waits) == 1
        driver.START_WALL = time.monotonic() - 561
        row, child = {}, Child()
        reject("expired_whole_deadline_never_enters_wait", lambda: driver.stop_child_bounded(child, row))
        assert row["termination_unresolved"] is True and child.waits == []
    finally:
        driver.os.killpg, driver.START_WALL = original_kill, original_start
    return {"synthetic_signal_calls": len(signals), "actual_OS_signals": 0, "actual_child_processes": 0}

def dispatch_checks(collector):
    intervals = [{"chunk_index": i, "job_id": "synthetic_%02d" % i,
                  "created_unix_ms": 100 + 100*(i//2) + i%2,
                  "terminal_unix_ms": 150 + 100*(i//2) + i%2}
                 for i in range(16)]
    result = accept("sixteen_original_intervals_peak_two", lambda: collector.authenticate_dispatch_intervals(intervals))
    assert result["conservative_peak_tasks"] == 2 and result["fixed_waves_valid"] is True
    simultaneous = copy.deepcopy(intervals)
    simultaneous[2]["created_unix_ms"] = 125
    reject("third_overlapping_original_task", lambda: collector.authenticate_dispatch_intervals(simultaneous))
    invalid = copy.deepcopy(intervals)
    invalid[0]["terminal_unix_ms"] = invalid[0]["created_unix_ms"]
    reject("zero_or_reversed_native_interval", lambda: collector.authenticate_dispatch_intervals(invalid))
    invalid = copy.deepcopy(intervals)
    invalid[0]["created_unix_ms"] = True
    reject("Boolean_timestamp_is_not_integer_clock", lambda: collector.authenticate_dispatch_intervals(invalid))
    tied = [{"chunk_index": i, "job_id": "synthetic_tie_%02d" % i,
             "created_unix_ms": 100 + 50*(i//2), "terminal_unix_ms": 150 + 50*(i//2)} for i in range(16)]
    result = accept("wave_boundary_tie_ends_before_start", lambda: collector.authenticate_dispatch_intervals(tied))
    assert result["conservative_peak_tasks"] == 2

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--preparation-freeze-sha256", required=True)
    p.add_argument("--output", required=True)
    args = p.parse_args()
    here = Path(__file__).resolve().parent
    raw = (here/"PREPARATION_FREEZE.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == args.preparation_freeze_sha256
    freeze = json.loads(raw)
    assert freeze["zero_model_preflight_authorized"] is True and freeze["final_execution_authorized"] is False
    assert freeze["git_readback_all_sources_equal"] is True
    captured = {}
    for name in ("resource_fixtures.py", "final_driver.py", "collector.py"):
        captured[name] = (here/name).read_bytes()
        assert pin(captured[name]) == freeze["files"][name]
    out = Path(args.output)
    out.mkdir()
    try:
        driver = module("fixture_driver_resource", captured["final_driver.py"], here/"final_driver.py")
        collector = module("fixture_collector_resource", captured["collector.py"], here/"collector.py")
        cleanup = cleanup_checks(driver)
        dispatch_checks(collector)
        save(out/"RESULT.json", {"status": "passed", "checks": CHECKS, "check_count": len(CHECKS), **cleanup,
            "source_freeze_sha256": args.preparation_freeze_sha256,
            "scope": "Synthetic child API and original-record interval checks only",
            "new_model_forwards": 0, "new_optimizer_steps": 0, "new_worlds": 0,
            "wall_seconds": time.monotonic()-START})
        print(json.dumps({"status": "passed", "checks": len(CHECKS), "new_worlds": 0}), flush=True)
    except BaseException as exc:
        save(out/"FAILURE.json", {"status": "failed", "type": type(exc).__name__, "message": str(exc),
             "completed_checks": CHECKS, "new_model_forwards": 0, "new_optimizer_steps": 0, "new_worlds": 0})
        raise

if __name__ == "__main__":
    main()
