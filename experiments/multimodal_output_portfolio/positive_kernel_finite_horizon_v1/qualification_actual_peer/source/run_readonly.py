"""One bounded local read-only audit; retains its own first result and streams."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time


def pin(path):
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def save(path, value):
    data = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    root = Path(__file__).resolve().parent.parent
    original = root.parent / "ndu_finite_horizon_qualification_v1"
    actual = root / "first_readonly_v1"
    actual.mkdir(exist_ok=False)
    source_before = {p.name: pin(p) for p in sorted((root / "source").glob("*.py"))}
    original_before = {name: pin(original / name) for name in
        ("ACTUAL.original.zip", "ARCHIVE_REPORT.json", "PROTOCOL.json", "SOURCE_MANIFEST.json")}
    request = {"argv": [sys.executable, "-I", "-B", str(root / "source/review_saved.py"),
        "--original", str(original), "--output", str(actual / "returns")],
        "cwd": str(root), "wall_seconds": 45, "cpu_soft_seconds": 20,
        "cpu_hard_seconds": 25, "address_space_bytes": 268435456,
        "file_size_bytes": 8388608, "automatic_retries": 0,
        "source_before": source_before, "original_before": original_before,
        "scope": "Local read-only artifact and saved Fraction arithmetic review; no candidate or new policy enumeration."}
    save(actual / "REQUEST.original.json", request)
    def limits():
        resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
        resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
        resource.setrlimit(resource.RLIMIT_FSIZE, (8388608, 8388608))
    started = time.monotonic()
    error = None
    returncode = None
    with (actual / "STDOUT.original").open("xb") as stdout, (actual / "STDERR.original").open("xb") as stderr:
        try:
            process = subprocess.Popen(request["argv"], cwd=root, stdout=stdout, stderr=stderr,
                                       preexec_fn=limits, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
            save(actual / "START.original.json", {"pid": process.pid, "local_process": True,
                 "request": pin(actual / "REQUEST.original.json"), "attempt": 1})
            try:
                returncode = process.wait(timeout=45)
            except subprocess.TimeoutExpired:
                process.kill()
                returncode = process.wait()
                raise
        except Exception as exc:
            error = {"type": type(exc).__name__, "message": str(exc)}
    source_after = {p.name: pin(p) for p in sorted((root / "source").glob("*.py"))}
    original_after = {name: pin(original / name) for name in original_before}
    save(actual / "SOURCE_AFTER.json", source_after)
    save(actual / "ORIGINAL_AFTER.json", original_after)
    result = actual / "returns/RESULT.json"
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    passed = returncode == 0 and error is None and source_before == source_after and original_before == original_after
    passed = passed and result.is_file() and json.loads(result.read_bytes()).get("passed") is True
    status = {"passed": passed, "returncode": returncode, "error": error,
        "wall_seconds": time.monotonic() - started, "child_user_seconds": usage.ru_utime,
        "child_system_seconds": usage.ru_stime, "child_peak_rss_kib": usage.ru_maxrss,
        "stdout": pin(actual / "STDOUT.original"), "stderr": pin(actual / "STDERR.original"),
        "source_unchanged": source_before == source_after, "original_unchanged": original_before == original_after,
        "result": pin(result) if result.is_file() else None, "automatic_retries": 0}
    save(actual / "STATUS.original.json", status)
    print(json.dumps(status, sort_keys=True))
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    main()
