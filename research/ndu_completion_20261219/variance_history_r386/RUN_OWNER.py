"""Finite frozen variance-history qualification owner."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

ROOT = Path(__file__).resolve().parent
CAP = 8 << 20


def read_pin(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= cap:
            raise ValueError("bounded regular input")
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if fields(before) != fields(after) or len(raw) != after.st_size or len(raw) > cap:
        raise ValueError("input changed during read")
    return raw, {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write_new(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False) + "\n").encode()
    if len(raw) > CAP:
        raise ValueError("complete result exceeds frozen retention bound")
    with path.open("xb") as output:
        output.write(raw)
        output.flush()
        os.fsync(output.fileno())
    fd = os.open(path.parent, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def stopped(signum, frame):
    raise RuntimeError("finite qualification signal " + str(signum))


def main():
    if len(sys.argv) != 2 or not (
            sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        raise ValueError("expected exact freeze SHA and -I -S -B")
    for kind, values in (
            (resource.RLIMIT_CPU, (30, 40)),
            (resource.RLIMIT_AS, (512 << 20, 512 << 20)),
            (resource.RLIMIT_FSIZE, (CAP, CAP)),
            (resource.RLIMIT_NOFILE, (64, 64)),
            (resource.RLIMIT_CORE, (0, 0))):
        resource.setrlimit(kind, values)
    allowed = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {allowed[0]})
    os.nice(max(0, 15 - os.getpriority(os.PRIO_PROCESS, 0)))
    for signum in (signal.SIGTERM, signal.SIGXCPU, signal.SIGALRM):
        signal.signal(signum, stopped)
    signal.alarm(45)
    freeze_raw, freeze_pin = read_pin(ROOT / "RUN_FREEZE.json", 65536)
    if freeze_pin["sha256"] != sys.argv[1]:
        raise ValueError("frozen request changed")
    freeze = json.loads(freeze_raw)
    if freeze["operation_key"] != "ndu-variance-history-fixed20-282018-v1":
        raise ValueError("operation identity")
    entries = freeze["files"]
    if type(entries) is not dict or not 1 <= len(entries) <= 24:
        raise ValueError("frozen file count")
    for name in entries:
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts or name != str(relative):
            raise ValueError("direct frozen relative path")
    interpreter = Path(sys.executable).resolve()
    if str(interpreter) != freeze["interpreter"]["path"]:
        raise ValueError("interpreter path changed")
    _, executable_before = read_pin(interpreter, 32 << 20)
    if executable_before != freeze["interpreter"]["pin"]:
        raise ValueError("interpreter whole bytes changed")
    before = {name: read_pin(ROOT / name, 1 << 20)[1] for name in entries}
    if before != entries:
        raise ValueError("source bytes changed")
    actual = ROOT / "actual_v1"
    actual.mkdir(mode=0o700)
    environment = {
        "python": sys.version, "executable": str(interpreter),
        "affinity": sorted(os.sched_getaffinity(0)),
        "nice": os.getpriority(os.PRIO_PROCESS, 0),
        "limits": {name: list(resource.getrlimit(getattr(resource, name))) for name in
                   ("RLIMIT_CPU", "RLIMIT_AS", "RLIMIT_FSIZE", "RLIMIT_NOFILE", "RLIMIT_CORE")}}
    write_new(actual / "START.json", {
        "operation_key": freeze["operation_key"], "freeze": freeze_pin,
        "sources_before": before, "interpreter_before": executable_before,
        "environment": environment, "scope": "FINITE_SYNTHETIC_VARIANCE_AFFINE_H_ONLY"})
    report, primary, secondary, after = {}, None, [], {}
    began = time.monotonic_ns()
    try:
        sys.path.insert(0, str(ROOT / "source"))
        from qualify_variance_history20 import run_fixed
        run_fixed(report)
        if report.get("status") != "COMPLETE":
            raise ValueError("qualification did not complete")
    except BaseException as error:
        primary = {"class": type(error).__name__, "message": str(error)[:8192]}
    finally:
        try:
            after = {name: read_pin(ROOT / name, 1 << 20)[1] for name in entries}
            _, executable_after = read_pin(interpreter, 32 << 20)
            if after != before or read_pin(ROOT / "RUN_FREEZE.json", 65536)[1] != freeze_pin:
                raise ValueError("source or freeze changed after actual")
            if executable_after != executable_before:
                raise ValueError("interpreter changed after actual")
        except BaseException as error:
            observed = {"class": type(error).__name__, "message": str(error)[:8192]}
            if primary is None:
                primary = observed
            else:
                secondary.append(observed)
    elapsed = time.monotonic_ns() - began
    result = {
        "schema": "hepta.variance-history.fixed20.local-actual.v1",
        "status": "PASS" if primary is None else "FAILED",
        "operation_key": freeze["operation_key"], "first_error": primary,
        "secondary_errors": secondary, "environment": environment,
        "sources_before": before, "sources_after": after,
        "interpreter_before": executable_before,
        "interpreter_after": locals().get("executable_after"),
        "elapsed_ns": str(elapsed), "qualification": report,
        "actual_generator_admitted": False, "HIA_execution": False,
        "new_model_calls": 0, "provider_calls": 0,
        "scope": "FINITE_SYNTHETIC_VARIANCE_F_AFFINE_H_REFERENCE",
        "standard_library_closure_pinned": False}
    result_pin = write_new(actual / "RESULT.json", result)
    signal.alarm(0)
    print(json.dumps({"status": result["status"], "result": result_pin,
                      "candidate_entered": report.get("candidate_entered"),
                      "candidate_returned": report.get("candidate_returned"),
                      "expected_refusals": report.get("expected_refusals"),
                      "checks_passed": report.get("checks_passed")}, sort_keys=True))
    return 0 if primary is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
