"""Create-only source-bound execution of twelve stub-only accounting contracts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import signal
import sys
import time
import traceback

sys.dont_write_bytecode = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--published-commit", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.published_commit):
        parser.error("A full frozen source commit is required")
    directory = Path(__file__).resolve().parent
    raw = (directory / "PROTOCOL.json").read_bytes()
    p = json.loads(raw)
    args.output.mkdir(parents=True, exist_ok=False)
    started, cpu, binding = time.time(), time.process_time(), {}
    for name, expected in p["source_git_blobs"].items():
        data = (directory / name).read_bytes()
        git = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        if git != expected:
            raise RuntimeError("Frozen source identity differs: " + name)
        binding[name] = {"git_blob": git, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    attempt = {"published_commit": args.published_commit, "started_unix": started, "source_binding": binding, "protocol_sha256": hashlib.sha256(raw).hexdigest(), "python": sys.version, "implementation": platform.python_implementation(), "resources": p["resources"], "scope": "Stub callable accounting; no real model or native runtime gate"}
    (args.output / "ATTEMPT.json").write_text(json.dumps(attempt, indent=2) + "\n")
    if not __debug__ or platform.python_implementation() != "CPython" or platform.python_version() != p["python"] or "torch" in sys.modules:
        raise RuntimeError("Registered nonoptimized standard-library-only CPython required")
    resource.setrlimit(resource.RLIMIT_CPU, (p["resources"]["cpu_seconds"], p["resources"]["cpu_seconds"] + 2))
    resource.setrlimit(resource.RLIMIT_AS, (p["resources"]["address_space_bytes"], p["resources"]["address_space_bytes"]))
    def interrupted(signum, frame):
        raise TimeoutError("Registered contract-check limit")
    signal.signal(signal.SIGALRM, interrupted)
    signal.signal(signal.SIGXCPU, interrupted)
    signal.alarm(p["resources"]["wall_seconds"])
    rows, fatal = [], None
    try:
        import contract_checks
        if [f.__name__ for f in contract_checks.SCENARIOS] != p["scenarios"]:
            raise RuntimeError("Frozen scenario order differs")
        with (args.output / "CASES.jsonl").open("x") as stream:
            for function in contract_checks.SCENARIOS:
                row = {"scenario": function.__name__, "passed": False}
                timed_out = False
                try:
                    row.update(passed=True, details=function())
                except Exception as exc:
                    row["error"] = traceback.format_exc()
                    timed_out = isinstance(exc, TimeoutError)
                rows.append(row)
                stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
                if timed_out:
                    raise TimeoutError("Contract deadline reached")
    except BaseException:
        fatal = traceback.format_exc()
    signal.alarm(0)
    failures = [row["scenario"] for row in rows if not row["passed"]]
    result = {"published_commit": args.published_commit, "scenarios": len(rows), "expected_scenarios": len(p["scenarios"]), "passed": sum(row["passed"] for row in rows), "failures": failures, "fatal": fatal, "torch_imported": "torch" in sys.modules, "wall_seconds": time.time() - started, "cpu_seconds": time.process_time() - cpu, "max_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    (args.output / "RESULT.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, allow_nan=False))
    return 0 if not fatal and not failures and len(rows) == len(p["scenarios"]) and not result["torch_imported"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
