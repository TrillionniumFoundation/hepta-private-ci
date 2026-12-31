"""Root owner for one reviewed v2 scalar run: 42 regression plus 18 boundary cases."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time
import traceback

ROOT = Path("/home/qian-qi/ndu-r383-strict-h-v2-282018-v1")
SOURCE = ROOT / "source"
OUTPUT = ROOT / "output"
FREEZE_SHA = "073ea57a6ed363e5b732a7ddacf186a3f8bcb5755a8c085ba31621f6b455226e"
CAP = 4 * 1024 * 1024

def digest(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def read_regular(path):
    current = ROOT
    if not stat.S_ISDIR(os.lstat(current).st_mode):
        raise RuntimeError("root is not a real directory")
    for part in path.relative_to(ROOT).parts[:-1]:
        current = current / part
        if not stat.S_ISDIR(os.lstat(current).st_mode):
            raise RuntimeError("parent is not a real directory")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        first = os.fstat(stream.fileno())
        if not stat.S_ISREG(first.st_mode) or first.st_nlink != 1:
            raise RuntimeError("exclusive regular file required")
        data = stream.read(CAP + 1)
        last = os.fstat(stream.fileno())
        identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        if identity(first) != identity(last) or len(data) != first.st_size or len(data) > CAP:
            raise RuntimeError("file changed or exceeded bound")
    return data

def inventory():
    raw = read_regular(SOURCE / "SOURCE_FREEZE.json")
    if digest(raw) != {"bytes": 1463, "sha256": FREEZE_SHA}:
        raise RuntimeError("freeze pin mismatch")
    freeze = json.loads(raw)
    rows = {}
    for row in freeze["files"]:
        path = Path(row["name"])
        if path.is_absolute() or ".." in path.parts or row["name"] in rows:
            raise RuntimeError("invalid frozen path")
        actual = digest(read_regular(SOURCE / path))
        if actual != {"bytes": row["bytes"], "sha256": row["sha256"]}:
            raise RuntimeError("source pin mismatch: " + row["name"])
        rows[row["name"]] = actual
    rows["SOURCE_FREEZE.json"] = digest(raw)
    if len(rows) != 8 or len(freeze["runtime_python"]) != 6:
        raise RuntimeError("source closure cardinality")
    return rows

def emit(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    if len(raw) > CAP:
        raise RuntimeError("owner output cap exceeded")
    with open(OUTPUT / name, "xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())

def child_limits():
    resource.setrlimit(resource.RLIMIT_CPU, (120, 125))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (CAP,) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (64,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.nice(15)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})


def install_sources():
    packet = read_regular(ROOT / "SOURCE_PACKET.json")
    if digest(packet) != {"bytes":51459,"sha256":"1374420e0ba4f895a005bfa90b0d035e6cf6fe2efff0e42c4419fa5793e546bb"}:
        raise RuntimeError("fixed source packet mismatch")
    data = json.loads(packet)
    expected_names = ["dyadic_interval.py","strict_h.py","saved_law_adapter.py","fraction_reference.py","QUALIFY_STRICT_H.py","QUALIFY_V2.py","V2_SOURCE_FREEZE.json","SOURCE_FREEZE.json"];
    if data["schema"] != "strict-h-v2-fixed-60-source-packet-v1" or [f["name"] for f in data["files"]] != expected_names:
        raise RuntimeError("fixed packet membership mismatch")
    for item in data["files"]:
        if digest(item["text"].encode("utf-8")) != {"bytes": item["bytes"], "sha256": item["sha256"]}:
            raise RuntimeError("packet source digest mismatch")
    SOURCE.mkdir()
    for item in data["files"]:
        with open(SOURCE / item["name"], "xb") as stream:
            stream.write(item["text"].encode("utf-8"))
            stream.flush()
            os.fsync(stream.fileno())
    inventory()

def main():
    install_sources()
    OUTPUT.mkdir()
    before = inventory()
    emit("BEFORE.json", before)
    args = [sys.executable, "-I", "-S", "-B", str(SOURCE / "QUALIFY_V2.py")]
    emit("REQUEST.json", {
        "schema": "strict-h-v2-fixed-60-root-run-v1", "argv": args,
        "cwd": str(SOURCE), "source_freeze_sha256": FREEZE_SHA,
        "fixed_cases": 60, "cpu_seconds_soft_hard": [120, 125],
        "address_space_bytes": 512 * 1024 * 1024, "file_size_bytes": CAP,
        "fd_limit": 64, "nice_adjustment": 15, "affinity_count": 1,
        "child_wall_seconds": 140, "term_grace_seconds": 3, "kill_grace_seconds": 3,
        "limits_scope": "single child, not a global cgroup guarantee",
        "models": 0, "provider_calls": 0, "joint_source_modified": False,
        "scope": "fixed 42 regression plus 18 boundary cases; not all 2048-bit fractions or a complete DAG"
    })
    start = time.monotonic()
    result = {"schema": "strict-h-v2-root-owner-result-v1", "status": "STARTED",
              "timed_out": False, "child_stopped": False}
    proc = None
    try:
        with open(OUTPUT / "STDOUT.original.json", "xb") as stdout, open(OUTPUT / "STDERR.original.txt", "xb") as stderr:
            proc = subprocess.Popen(args, cwd=SOURCE, stdin=subprocess.DEVNULL,
                                    stdout=stdout, stderr=stderr,
                                    start_new_session=True, preexec_fn=child_limits)
            result["pid"] = proc.pid
            try:
                proc.wait(timeout=140)
            except subprocess.TimeoutExpired:
                result["timed_out"] = True
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    proc.wait(timeout=3)
            result["returncode"] = proc.returncode
            result["child_stopped"] = proc.returncode is not None
            stdout.flush()
            stderr.flush()
            os.fsync(stdout.fileno())
            os.fsync(stderr.fileno())
        original = read_regular(OUTPUT / "STDOUT.original.json")
        errors = read_regular(OUTPUT / "STDERR.original.txt")
        result["stdout"] = digest(original)
        result["stderr"] = digest(errors)
        if proc.returncode == 0 and not result["timed_out"]:
            report = json.loads(original)
            if report["status"] != "COMPLETE" or report["cases_started"] != 60 or report["cases_completed"] != 60:
                raise RuntimeError("fixed menu completion mismatch")
            for key in ("cases_completed", "predicate_checks", "completed_saved_law_isqrt_calls"):
                result[key] = report[key]
            result["scientific_status"] = report["status"]
            result["status"] = "PASS"
        else:
            result["status"] = "FAILED"
    except Exception as error:
        result.update(status="FAILED", error_type=type(error).__name__,
                      error=str(error), traceback=traceback.format_exc())
    finally:
        result["wall_seconds"] = time.monotonic() - start
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        result["child_rusage"] = {"user_seconds": usage.ru_utime,
                                 "system_seconds": usage.ru_stime, "max_rss_kib": usage.ru_maxrss}
        try:
            after = inventory()
            emit("AFTER.json", after)
            result["sources_unchanged"] = before == after
            if before != after:
                result["status"] = "FAILED"
        except Exception as error:
            result.update(status="FAILED", source_postcheck_error=str(error))
        emit("RESULT.json", result)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "PASS" else 1

if __name__ == "__main__":
    raise SystemExit(main())
