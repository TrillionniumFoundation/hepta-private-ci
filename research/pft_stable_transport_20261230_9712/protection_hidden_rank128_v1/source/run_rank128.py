"""One process, bounded fixed-input rank audit; no child or retries."""
import hashlib
import json
import os
import resource
import signal
import stat
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
CORE_NAME = "rank128_core.py"
CORE_PIN = {"bytes": 18710,
            "sha256": "763c74ccc3d99ab7d7a1928e28bd7fb2a290f52719531c7f9480b21f12ad51bf"}
INPUT_CAP = 131072
OUTPUT_CAP = 262144
SOURCE_CAP = 32768

def canonical(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"),
            ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")

def require(ok, code):
    if not ok:
        raise RuntimeError(code)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def read_source(path, io, expected=None):
    io["reads_attempted"] += 1
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= SOURCE_CAP,
                "SOURCE_TYPE_SIZE")
        raw = os.read(fd, SOURCE_CAP + 1)
        io["reads_returned"] += 1
        io["bytes_read"] += len(raw)
        after = os.fstat(fd)
        fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        require(fields(before) == fields(after) and len(raw) == before.st_size,
                "SOURCE_CHANGED_OR_SHORT")
        pin = identity(raw)
        if expected is not None:
            require(pin == expected, "SOURCE_PIN")
    finally:
        os.close(fd)
    io["reads_validated"] += 1
    return pin

def main():
    started = time.monotonic()
    cutoff = started + 45.0
    out = {"schema": "pft.protected-hidden-rank128.once.v1",
           "completed": False, "status": "entered", "errors": [],
           "source_before": {}, "source_after": {},
           "source_io": {"reads_attempted": 0, "reads_returned": 0,
                         "reads_validated": 0, "bytes_read": 0},
           "stdin_bytes": None, "core_trace": {}, "result": None,
           "model_calls": 0, "NPZ_reads": 0, "gate_queries": 0,
           "child_processes": 0, "automatic_retry": False,
           "requested_limits": {"cpu_soft_seconds": 30, "cpu_hard_seconds": 35,
              "address_space_bytes": 268435456, "affinity_count": 1,
              "wall_seconds": 45, "stdout_bytes": OUTPUT_CAP}}
    def expired(signum, frame):
        raise TimeoutError("WALL_OR_CPU_SIGNAL:" + str(signum))
    def checkpoint():
        require(time.monotonic() < cutoff, "WALL_DEADLINE")
    try:
        require(sys.platform.startswith("linux") and sys.flags.isolated == 1 and
                sys.dont_write_bytecode, "LINUX_ISOLATED_FLAGS")
        signal.signal(signal.SIGALRM, expired)
        signal.signal(signal.SIGXCPU, expired)
        signal.setitimer(signal.ITIMER_REAL, 45.0)
        cpu = min(os.sched_getaffinity(0))
        os.sched_setaffinity(0, {cpu})
        resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
        resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        if os.nice(0) < 15:
            os.nice(15 - os.nice(0))
        out["applied_limits"] = {
            "cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "address_space": list(resource.getrlimit(resource.RLIMIT_AS)),
            "affinity": sorted(os.sched_getaffinity(0)), "nice": os.nice(0)}
        require(out["applied_limits"]["cpu"] == [30, 35] and
                out["applied_limits"]["address_space"] == [268435456, 268435456] and
                out["applied_limits"]["affinity"] == [cpu] and
                out["applied_limits"]["nice"] >= 15, "LIMITS_READBACK")

        require(Path(__file__).name == "run_rank128.py", "RUNNER_FILENAME")
        for name, pin in ((CORE_NAME, CORE_PIN), ("run_rank128.py", None)):
            out["source_before"][name] = read_source(BASE / name, out["source_io"], pin)
        checkpoint()
        sys.path.insert(0, str(BASE))
        import rank128_core
        raw = sys.stdin.buffer.read(INPUT_CAP + 1)
        out["stdin_bytes"] = len(raw)
        require(len(raw) <= INPUT_CAP, "STDIN_CAP")
        out["stdin_identity"] = identity(raw)
        checkpoint()
        out["result"] = rank128_core.audit(raw, out["core_trace"], checkpoint)
        checkpoint()
        out["completed"] = out["result"]["completed"] is True
        out["status"] = out["result"]["status"]
    except BaseException as exc:
        out["errors"].append({"stage": "run", "type": type(exc).__name__,
                              "message": str(exc)[:384]})
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0.0)
        for name, pin in ((CORE_NAME, CORE_PIN), ("run_rank128.py", None)):
            try:
                out["source_after"][name] = read_source(BASE / name, out["source_io"], pin)
            except BaseException as exc:
                out["errors"].append({"stage": "source_after:" + name,
                    "type": type(exc).__name__, "message": str(exc)[:384]})
        if out["source_before"] != out["source_after"] or len(out["source_after"]) != 2:
            out["errors"].append({"stage": "source_identity",
                                 "type": "IntegrityError", "message": "SOURCE_PRE_POST"})
        elapsed = time.monotonic() - started
        if elapsed > 45.0:
            out["errors"].append({"stage": "deadline", "type": "TimeoutError",
                                 "message": "TERMINAL_OBSERVATION_AFTER_45_SECONDS"})
        usage = resource.getrusage(resource.RUSAGE_SELF)
        out["observed_process_snapshot"] = {
            "cpu_user_seconds": usage.ru_utime,
            "cpu_system_seconds": usage.ru_stime,
            "peak_rss_kib": usage.ru_maxrss,
            "wall_seconds": elapsed,
            "scope": "Same process through this snapshot; excludes final serialization/output and external controller."}
        out["runtime"] = {"python": sys.version, "executable": sys.executable,
                          "platform": sys.platform,
                          "machine": os.uname().machine if hasattr(os, "uname") else None}
        if out["errors"]:
            out["completed"] = False
            out["status"] = "failed_with_partial_work"
        encoded = canonical(out)
        if len(encoded) > OUTPUT_CAP:
            # Explicit incomplete fallback; never mislabel a truncated witness as complete.
            encoded = canonical({"schema": out["schema"], "completed": False,
                "status": "failed_output_cap", "would_be_bytes": len(encoded),
                "errors": out["errors"], "stdin_identity": out.get("stdin_identity"),
                "observed_process_snapshot": out["observed_process_snapshot"],
                "partial_output_retained": False})
            out["completed"] = False
        require(len(encoded) <= OUTPUT_CAP, "FALLBACK_OUTPUT_CAP")
        require(sys.stdout.buffer.write(encoded) == len(encoded), "STDOUT_SHORT_WRITE")
        sys.stdout.buffer.flush()
    return 0 if out["completed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
