"""Retain startup refusals as well as recursively reaped phase CPU costs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent.parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=("prepare","build","qualify","actual"), required=True)
    parser.add_argument("--attempt", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    args = parser.parse_args()
    if not args.attempt or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789_-" for c in args.attempt):
        raise ValueError("bounded plain attempt name required")
    destination = ROOT / "candidate/observers" / args.attempt
    destination.mkdir(parents=True, exist_ok=False, mode=0o700)
    record = {"schema": "pft.hia-raw-f64-bank4-phase-outer-cost.v1", "phase": args.phase,
              "attempt": args.attempt, "child_launched": False, "supervisor_terminal_confirmed": False,
              "observer_source_sha256": sha(Path(__file__).read_bytes())}
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    wall = time.monotonic(); cpu = time.process_time(); code = 1
    try:
        protocol_raw = (ROOT / "candidate/protocol.private.json").read_bytes()
        if sha(protocol_raw) != args.protocol_sha256:
            raise ValueError("observer protocol identity mismatch")
        protocol = json.loads(protocol_raw)
        driver = ROOT / "candidate/run_raw_f64_bank4.py"
        pin = next(item for item in protocol["inputs"] if item["path"] == "candidate/run_raw_f64_bank4.py")
        source = driver.read_bytes()
        if len(source) != pin["bytes"] or sha(source) != pin["sha256"]:
            raise ValueError("observer driver identity mismatch")
        record.update(protocol_sha256=args.protocol_sha256, frozen_driver_sha256=pin["sha256"])
        command = [sys.executable, "-I", "-B", str(driver), "--phase", args.phase]
        with (destination / "stdout.txt").open("xb") as stdout, (destination / "stderr.txt").open("xb") as stderr:
            result = subprocess.Popen(command, stdout=stdout, stderr=stderr, stdin=subprocess.DEVNULL)
            record.update(child_launched=True, supervisor_pid=result.pid, command=command)
            # The frozen supervisor owns all child/group cleanup and wall bounds.
            # This observer never signals a PID or a process group.
            code = result.wait()
            record["exit_code"] = code
            record["supervisor_terminal_confirmed"] = True
    except BaseException as error:
        record.update(observer_error_type=type(error).__name__, observer_error=str(error),
                      observer_traceback=traceback.format_exc())
    finally:
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        record.update(wall_seconds=time.monotonic() - wall,
                      observer_self_cpu_seconds=time.process_time() - cpu,
                      children_cpu_seconds={"user_delta": after.ru_utime - before.ru_utime,
                          "system_delta": after.ru_stime - before.ru_stime,
                          "total_delta": after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime,
                          "scope": "reaped supervisor and recursively reaped bounded phase child; build additionally includes its owned compiler/linker",
                          "complete_supervisor_cost": record["supervisor_terminal_confirmed"]},
                      children_maxrss_bytes=after.ru_maxrss * 1024)
        for name in ("stdout.txt", "stderr.txt"):
            path = destination / name
            record[name] = {"present": path.is_file()}
            if path.is_file():
                raw = path.read_bytes(); record[name].update(bytes=len(raw), sha256=sha(raw))
        with (destination / "COST.private.json").open("x") as output:
            json.dump(record, output, indent=2, sort_keys=True); output.write("\n")
        descriptor=os.open(destination / "COST.private.json",os.O_RDONLY|os.O_NOFOLLOW)
        try:os.fsync(descriptor)
        finally:os.close(descriptor)
        directory=os.open(destination,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fsync(directory)
        finally:os.close(directory)
    print(json.dumps(record, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
