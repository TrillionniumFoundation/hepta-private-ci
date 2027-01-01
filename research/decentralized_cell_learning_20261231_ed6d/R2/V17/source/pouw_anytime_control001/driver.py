"""One frozen new anytime-mixture statistical control; no training, network, or old scientific replay."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()

def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def main():
    root = Path(sys.argv[1])
    out = Path(sys.argv[2])
    manifest_sha = sys.argv[3]
    if len(sys.argv) != 4 or not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        raise RuntimeError("fixed isolated invocation required")
    manifest_raw = (root / "SOURCE_MANIFEST.json").read_bytes()
    if hashlib.sha256(manifest_raw).hexdigest() != manifest_sha:
        raise RuntimeError("manifest differs")
    manifest = json.loads(manifest_raw)
    def source_check():
        rows = {}
        for name, expected in manifest["files"].items():
            if name not in {"primary.py", "reference.py", "driver.py", "PLAN.json"}:
                raise RuntimeError("unexpected source member")
            actual = digest((root / name).read_bytes())
            if actual != expected:
                raise RuntimeError("source changed: " + name)
            rows[name] = actual
        if len(rows) != 4:
            raise RuntimeError("missing source")
        return rows
    before = source_check()
    plan = json.loads((root / "PLAN.json").read_bytes())
    out.mkdir(exist_ok=False)
    def save(name, value):
        raw = encode(value)
        if "/" in name or len(raw) > 1048576:
            raise RuntimeError("output file bound")
        total = sum(p.stat().st_size for p in out.iterdir() if p.is_file())
        if total + len(raw) > 4194304:
            raise RuntimeError("output total bound")
        with (out / name).open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        if (out / name).read_bytes() != raw:
            raise RuntimeError("output readback")
        return digest(raw)
    wall = time.monotonic_ns()
    cpu = time.process_time_ns()
    blocked = signal.pthread_sigmask(signal.SIG_BLOCK, set())
    required = {signal.SIGALRM, signal.SIGTERM, signal.SIGINT, signal.SIGXCPU}
    save("START.json", {"manifest_sha256": manifest_sha, "plan": plan, "sources": before,
                       "python": {"version": sys.version, "executable": str(Path(sys.executable).resolve()),
                                  **digest(Path(sys.executable).resolve().read_bytes())},
                       "blocked_signals": sorted(map(int, blocked)),
                       "limits": {"cpu_seconds": [60, 75], "address_space_bytes": 268435456,
                                  "wall_seconds_after_alarm": 90, "file_bytes": 1048576,
                                  "retained_bytes": 4194304},
                       "single_process": True, "automatic_retry": False})
    result = {"schema": "hepta.pouw.anytime-mixture.actual.v1", "status": "started",
              "primary_entries": 0, "reference_entries": 0, "random_draws": 0,
              "models_fit": 0, "old_scientific_calls": 0, "adoptions": 0}
    try:
        if blocked.intersection(required):
            raise RuntimeError("required signal inherited blocked")
        def stop(number, frame):
            raise RuntimeError("finite control interrupted: " + str(number))
        for number in required:
            signal.signal(number, stop)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        if sys.platform != "linux" or resource.getrlimit(resource.RLIMIT_CORE) != (0, 0):
            raise RuntimeError("Linux zero core limit required")
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
        libc.prctl.restype = ctypes.c_int
        if libc.prctl(4, 0, 0, 0, 0) != 0 or libc.prctl(3, 0, 0, 0, 0) != 0:
            raise RuntimeError("nondumpable guard failed")
        result["nondumpable_at_entry"] = True
        resource.setrlimit(resource.RLIMIT_CPU, (60, 75))
        resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1048576, 1048576))
        signal.setitimer(signal.ITIMER_REAL, 90)
        sys.path.insert(0, str(root))
        import primary
        result["primary_entries"] += 1
        primary_result = primary.run_primary(plan)
        result["primary"] = save("PRIMARY.json", primary_result)
        save("PRIMARY_SEAL.json", {"primary": result["primary"], "reference_imported": False,
                                   "sources": source_check()})
        import reference
        result["reference_entries"] += 1
        reference_result = reference.run_reference(primary_result)
        result["reference"] = save("REFERENCE.json", reference_result)
        if digest(encode(primary_result)) != result["primary"]:
            raise RuntimeError("reference changed sealed primary")
        result["source_after"] = source_check()
        if libc.prctl(3, 0, 0, 0, 0) != 0 or resource.getrlimit(resource.RLIMIT_CORE) != (0, 0):
            raise RuntimeError("core guard changed")
        result["nondumpable_at_exit"] = True
        result["blocked_signals_after"] = sorted(map(int, signal.pthread_sigmask(signal.SIG_BLOCK, set())))
        if required.intersection(result["blocked_signals_after"]):
            raise RuntimeError("guard signal became blocked")
        from fractions import Fraction
        result["summary"] = [{"name": arm["name"],
                              "exact_family_false_accept": arm["exact_family_false_accept"],
                              "display_family_probability": float(Fraction(arm["exact_family_false_accept"])),
                              "never_accept_by_horizon": arm["never_accept_by_horizon"],
                              "summaries": arm["summaries"]}
                             for arm in primary_result["arms"]]
        result["reference_counts"] = {k: reference_result[k] for k in
                                       ("literal_paths", "unique_patterns", "threshold_comparisons",
                                        "literal_wealth_checks", "checks")}
        result["status"] = "passed"
    except BaseException as error:
        result["status"] = "failed"
        result["error"] = {"type": type(error).__name__, "message": str(error),
                           "traceback": traceback.format_exc()}
        save("FAILURE.json", result["error"])
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result["wall_ns_before_final_receipt"] = time.monotonic_ns() - wall
    result["cpu_ns_before_final_receipt"] = time.process_time_ns() - cpu
    result["process_usage_before_final_receipt"] = {"user_seconds": usage.ru_utime,
                                                   "system_seconds": usage.ru_stime,
                                                   "peak_rss_KiB": usage.ru_maxrss}
    result["retained_before_final_receipt"] = [{"path": p.name, **digest(p.read_bytes())}
                                             for p in sorted(out.iterdir()) if p.is_file()]
    save("RESULT.json", result)
    print(json.dumps(result, sort_keys=True))
    sys.stdout.flush()
    os._exit(0 if result["status"] == "passed" else 1)

if __name__ == "__main__":
    main()
