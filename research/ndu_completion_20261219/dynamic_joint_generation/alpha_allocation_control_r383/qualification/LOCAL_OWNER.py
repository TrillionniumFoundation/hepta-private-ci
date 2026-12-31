from __future__ import annotations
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

ROOT = Path(__file__).resolve().parent
LIMIT = 4 * 1024 * 1024

def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def snapshot(path, expected):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise RuntimeError("source must be regular single-link file")
        raw = b""
        while len(raw) <= 131072:
            block = os.read(fd, min(65536, 131073-len(raw)))
            if not block:
                break
            raw += block
        after = os.fstat(fd)
        fields = ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink",
                  "st_size", "st_mtime_ns", "st_ctime_ns")
        meta = lambda s: {key: str(getattr(s, key)) for key in fields}
        if meta(before) != meta(after) or meta(after) != meta(path.lstat()):
            raise RuntimeError("source metadata changed")
        if pin(raw) != expected:
            raise RuntimeError("source content pin mismatch: " + path.name)
        return {"path": str(path), **pin(raw), "metadata": meta(after)}
    finally:
        os.close(fd)

def new_json(name, value):
    raw = encoded(value)
    fd = os.open(ROOT / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
    try:
        offset = 0
        while offset < len(raw):
            written = os.write(fd, raw[offset:])
            if written <= 0:
                raise RuntimeError("write made no progress")
            offset += written
        os.fsync(fd)
    finally:
        os.close(fd)

def usage():
    value = resource.getrusage(resource.RUSAGE_CHILDREN)
    return {"user_seconds": value.ru_utime, "system_seconds": value.ru_stime,
            "max_rss_kib": value.ru_maxrss}

def main():
    os.umask(0o077)
    if len(sys.argv) != 2:
        raise RuntimeError("exact freeze hash required")
    raw_freeze = (ROOT / "RUN_FREEZE.json").read_bytes()
    if hashlib.sha256(raw_freeze).hexdigest() != sys.argv[1]:
        raise RuntimeError("run freeze changed")
    freeze = json.loads(raw_freeze)
    specs = dict(freeze["sources"])
    specs["LOCAL_OWNER.py"] = freeze["owner_source"]
    specs["RUN_FREEZE.json"] = pin(raw_freeze)
    before = {name: snapshot(ROOT / name, value) for name, value in specs.items()}
    interpreter = Path(freeze["interpreter"]["path"])
    if pin(interpreter.read_bytes()) != {key: freeze["interpreter"][key]
                                       for key in ("bytes", "sha256")}:
        raise RuntimeError("interpreter content changed")
    if not sys.version_info >= (3, 11) or sys.platform != "linux":
        raise RuntimeError("runtime contract mismatch")
    initial_bytes = sum(p.stat().st_size for p in ROOT.iterdir() if p.is_file())
    vfs = os.statvfs(ROOT)
    if initial_bytes + 2*1048576 + 262144 > LIMIT or vfs.f_bavail*vfs.f_frsize < LIMIT:
        raise RuntimeError("artifact capacity insufficient")
    command = [str(interpreter), "-I", "-S", "-B", "QUALIFY_ALLOCATION20.py",
               freeze["sources"]["QUALIFY_ALLOCATION20.py"]["sha256"],
               str(freeze["sources"]["QUALIFY_ALLOCATION20.py"]["bytes"])]
    start = {"schema": "hepta.r383.allocation.fixed20.local-start.v1",
             "owner_id": freeze["owner_id"], "command": command, "cwd": str(ROOT),
             "source_before": before, "interpreter": freeze["interpreter"],
             "outer_wall_limit_seconds": 45, "source_only_before_this_launch": True,
             "child_launch_attempts": 1, "initial_artifact_bytes": initial_bytes,
             "utc_start_observation_ns": str(time.time_ns())}
    new_json("START.json", start)
    result = {"schema": "hepta.r383.allocation.fixed20.local-execution.v1",
              "owner_id": freeze["owner_id"], "status": "FAILED_OR_UNKNOWN",
              "first_error": None, "timed_out": False, "exit_code": None,
              "child_pid": None, "command": command, "source_before": before,
              "source_after": {}, "source_integrity_errors": [],
              "stdout_closed_after_child_terminal": False,
              "stderr_closed_after_child_terminal": False}
    child = None
    begun = time.monotonic()
    use_before = usage()
    try:
        with open(ROOT / "STDOUT.original.json", "xb", buffering=0) as stdout, \
             open(ROOT / "STDERR.original.txt", "xb", buffering=0) as stderr:
            child = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                                     stdout=stdout, stderr=stderr,
                                     start_new_session=True, close_fds=True,
                                     env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8",
                                          "PYTHONIOENCODING": "utf-8"})
            result["child_pid"] = child.pid
            try:
                result["exit_code"] = child.wait(timeout=45)
                result["status"] = "EXITED"
            except subprocess.TimeoutExpired:
                result["timed_out"] = True
                result["status"] = "TIMED_OUT"
                os.killpg(child.pid, signal.SIGKILL)
                result["exit_code"] = child.wait(timeout=5)
            stdout.flush()
            stderr.flush()
            os.fsync(stdout.fileno())
            os.fsync(stderr.fileno())
        result["stdout_closed_after_child_terminal"] = True
        result["stderr_closed_after_child_terminal"] = True
    except BaseException as exc:
        result["first_error"] = {"class": type(exc).__name__, "message": str(exc)}
        if child is not None and child.poll() is None:
            try:
                os.killpg(child.pid, signal.SIGKILL)
                result["exit_code"] = child.wait(timeout=5)
            except BaseException as cleanup:
                result["cleanup_error"] = {"class": type(cleanup).__name__,
                                           "message": str(cleanup)}
    finally:
        result["wall_elapsed_seconds"] = time.monotonic() - begun
        result["child_usage_before"] = use_before
        result["child_usage_after"] = usage()
        for name, value in specs.items():
            try:
                result["source_after"][name] = snapshot(ROOT / name, value)
            except BaseException as exc:
                result["source_integrity_errors"].append(
                    {"file": name, "class": type(exc).__name__, "message": str(exc)})
        result["source_identity_equal"] = result["source_after"] == before
        result["streams"] = {}
        for name in ("STDOUT.original.json", "STDERR.original.txt"):
            path = ROOT / name
            result["streams"][name] = pin(path.read_bytes()) if path.exists() else None
        result["actual_artifact_bytes_before_receipt"] = sum(
            p.stat().st_size for p in ROOT.iterdir() if p.is_file())
        new_json("EXECUTION.json", result)
        actual_total = sum(p.stat().st_size for p in ROOT.iterdir() if p.is_file())
        print(json.dumps({"status": result["status"], "exit_code": result["exit_code"],
                          "owner_id": result["owner_id"], "wall_elapsed_seconds":
                          result["wall_elapsed_seconds"], "streams": result["streams"],
                          "source_identity_equal": result["source_identity_equal"],
                          "artifact_bytes": actual_total, "within_4MiB": actual_total <= LIMIT}))
    return 0 if (result["status"] == "EXITED" and result["exit_code"] == 0
                 and result["source_identity_equal"]
                 and not result["source_integrity_errors"]) else 1

if __name__ == "__main__":
    raise SystemExit(main())
