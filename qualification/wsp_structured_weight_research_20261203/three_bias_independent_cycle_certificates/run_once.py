"""One waited, bounded, fixed-child certification; no unknown-descendant proof."""
import time
START = time.monotonic()
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import traceback


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pin(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, obj):
    data = (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode()
    with Path(path).open("xb") as out:
        out.write(data); out.flush(); os.fsync(out.fileno())
    require(Path(path).read_bytes() == data, "receipt readback")


def stop_alarm(signum, frame):
    raise TimeoutError("one fixed child wall budget")


def main():
    if sys.flags.optimize != 0:
        raise RuntimeError("unoptimized owner required")
    parser = argparse.ArgumentParser(); parser.add_argument("--protocol", required=True)
    parser.add_argument("--output", required=True); args = parser.parse_args()
    out = Path(args.output); owned = False; proc = None; usage = None; status = None; error = None
    started = None; child_start = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        proto = json.loads(Path(args.protocol).read_bytes())
        require(pin(__file__) == proto["owner"] and pin(sys.executable) == proto["python"], "owner/python pins")
        require(proto["status"] == "FROZEN_ROOT_AUTHORIZED", "frozen scope")
        out.mkdir(exist_ok=False); owned = True
        signal.signal(signal.SIGALRM, stop_alarm); signal.alarm(12)
        with (out / "STDOUT.raw").open("xb") as stdout, (out / "STDERR.raw").open("xb") as stderr:
            env = dict(os.environ); env.update(PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1")
            started = time.monotonic()
            proc = subprocess.Popen([sys.executable, "-B", proto["checker_path"], "--protocol", args.protocol,
                                     "--output", str(out / "RESULT.json")], stdout=stdout, stderr=stderr,
                                    env=env, start_new_session=True)
            _, status, usage = os.wait4(proc.pid, 0)
            proc.returncode = os.waitstatus_to_exitcode(status)
            stdout.flush(); os.fsync(stdout.fileno()); stderr.flush(); os.fsync(stderr.fileno())
        require(proc.returncode == 0, "checker exited unsuccessfully")
        result = json.loads((out / "RESULT.json").read_bytes())
        require(result["status"] == "PASS" and result["protocol"] == pin(args.protocol), "result identity/status")
        require(result["source"] == proto["checker"] and len(result["cases"]) == 6, "all six certificate results")
        require(pin(sys.executable) == proto["python"] and pin(__file__) == proto["owner"], "postexecution pins")
    except BaseException:
        error = traceback.format_exc()
    finally:
        signal.alarm(0)
        if proc is not None and usage is None:
            try:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                _, status, usage = os.wait4(proc.pid, 0)
                proc.returncode = os.waitstatus_to_exitcode(status)
            except BaseException:
                error = (error or "") + "\nCLEANUP: " + traceback.format_exc()
    artifacts = {}
    if owned:
        try:
            artifacts = {p.name: pin(p) for p in sorted(out.iterdir()) if p.is_file()}
        except BaseException:
            error = (error or "") + "\nARTIFACT_HASH: " + traceback.format_exc()
    self_usage = resource.getrusage(resource.RUSAGE_SELF)
    own_cpu = self_usage.ru_utime + self_usage.ru_stime
    child_cpu = None if usage is None else usage.ru_utime + usage.ru_stime
    total = None if child_cpu is None else own_cpu + child_cpu
    wall = time.monotonic() - START
    finite = all(v is None or (math.isfinite(v) and v >= 0) for v in (own_cpu, child_cpu, total, wall))
    passed = error is None and usage is not None and finite and total <= 5 and wall <= 10
    current_children = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = {"status": "PASS" if passed else "FAILED", "error": error,
               "owner_CPU_seconds_through_snapshot": own_cpu, "waited_child_CPU_seconds": child_cpu,
               "combined_CPU_seconds_through_snapshot": total, "wall_seconds_through_snapshot": wall,
               "wait_status": status, "exit_code": None if proc is None else proc.returncode,
               "owner_initial_RUSAGE_CHILDREN_CPU": child_start.ru_utime + child_start.ru_stime,
               "owner_final_RUSAGE_CHILDREN_CPU": current_children.ru_utime + current_children.ru_stime,
               "cost_scope": "Full waited direct child including imports/output/exit; owner RUSAGE_SELF through final snapshot and entry wall through snapshot. Final small receipt serialization/readback/fsync and stdout excluded. No absolute-zero inherited-child assertion or unknown-descendant proof.",
               "new_scientific_runs": 1 if proc is not None else 0,
               "original_executor_failure_unchanged": True, "artifacts": artifacts}
    if owned:
        try:
            save(out / "EXTERNAL_COST.json", receipt)
        except BaseException:
            receipt["status"] = "FAILED_RECEIPT"; receipt["receipt_error"] = traceback.format_exc(); passed = False
    print(json.dumps(receipt, sort_keys=True), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
