"""One bounded exact-reference execution after independent protocol review."""
from hashlib import sha256
from pathlib import Path
import importlib
import json
import os
import resource
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent
START = time.monotonic()
OUT = ROOT / "actual_r0"


def wall():
    if time.monotonic() - START > 30:
        raise TimeoutError("reference wall budget")


def alarm_handler(signum, frame):
    raise TimeoutError("reference timer")


def sources(protocol):
    rows = {}
    for name, expected in protocol["sources"].items():
        path = ROOT / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 32768:
            raise ValueError("bounded regular frozen source required")
        raw = path.read_bytes()
        rows[name] = {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}
        if rows[name] != expected:
            raise ValueError("frozen source mismatch: " + name)
    return rows


def durable(name, value):
    def fraction(item):
        from fractions import Fraction
        if type(item) is Fraction:
            return [str(item.numerator), str(item.denominator)]
        raise TypeError(type(item).__name__)
    raw = (json.dumps(value, default=fraction, sort_keys=True, indent=2) + "\n").encode()
    if len(raw) > 1048576:
        raise ValueError("bounded reference result")
    with (OUT / name).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    descriptor = os.open(OUT, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def main():
    if sys.platform != "linux" or sys.version_info < (3, 10):
        raise RuntimeError("frozen Linux/Python >=3.10 reference profile")
    signal.signal(signal.SIGXCPU, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGXCPU})
    if (signal.getsignal(signal.SIGXCPU) != signal.SIG_DFL
            or signal.SIGXCPU in signal.pthread_sigmask(signal.SIG_BLOCK, set())):
        raise RuntimeError("CPU signal disposition or mask")
    resource.setrlimit(resource.RLIMIT_CPU, (20, 21))
    resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4194304, 4194304))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    allowed = os.sched_getaffinity(0)
    if not allowed:
        raise RuntimeError("no allowed CPU")
    os.sched_setaffinity(0, {min(allowed)})
    signal.signal(signal.SIGALRM, alarm_handler)
    signal.setitimer(signal.ITIMER_REAL, 30)
    protocol_raw = (ROOT / "PROTOCOL_R0.json").read_bytes()
    if len(protocol_raw) > 32768:
        raise ValueError("bounded protocol")
    protocol = json.loads(protocol_raw)
    runtime = protocol["runtime"]
    executable_hash = sha256()
    with Path(sys.executable).resolve().open("rb") as stream:
        for block in iter(lambda: stream.read(32768), b""):
            executable_hash.update(block)
    if (sys.implementation.name != runtime["implementation"]
            or sys.version != runtime["version"]
            or executable_hash.hexdigest() != runtime["executable_sha256"]):
        raise ValueError("frozen interpreter identity")
    before = sources(protocol)
    OUT.mkdir(exist_ok=False)
    try:
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(ROOT))
        result = importlib.import_module("verify_metadata").run()
        if (len(result["migration_cases"]) != 7 or len(result["refusals"]) != 32
                or result["independent_hidden_path_visits"] != 148):
            raise AssertionError("frozen case identity/count")
        result["source_before"] = before
        result["source_after"] = sources(protocol)
        result["protocol_sha256"] = sha256(protocol_raw).hexdigest()
        result["runtime"] = {"python": sys.version,
                             "executable_sha256": executable_hash.hexdigest(),
                             "cpu_affinity": list(os.sched_getaffinity(0))}
        result["cpu_seconds_before_publication"] = resource.getrusage(resource.RUSAGE_SELF).ru_utime + resource.getrusage(resource.RUSAGE_SELF).ru_stime
        result["elapsed_seconds_before_publication"] = time.monotonic() - START
        wall()
        durable("RESULT_R0.json", result)
        wall()
        print(json.dumps({"status": "passed", "cases": 7, "refusals": 32,
                          "new_scientific_samples": 0, "native_calls": 0}), flush=True)
        wall()
        signal.setitimer(signal.ITIMER_REAL, 0)
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        durable("FAILURE_R0.json", {"status": "failed", "type": type(error).__name__,
                                   "message": str(error), "elapsed": time.monotonic() - START})
        raise


if __name__ == "__main__":
    main()
