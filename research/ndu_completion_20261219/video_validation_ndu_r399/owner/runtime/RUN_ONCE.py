"""One create-only transport with bounded kill/reap after every unfinished launch."""
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent

IO_ERRORS = []


def describe(error, where):
    raw = str(error).encode("utf-8", "backslashreplace")
    prefix = raw[:8192].decode("utf-8", "ignore").encode()
    return dict(where=where, error_class=type(error).__name__, message=prefix.decode(),
        message_utf8_bytes=len(raw), message_sha256=hashlib.sha256(raw).hexdigest(),
        retained_prefix_bytes=len(prefix), retained_complete=len(prefix)==len(raw),
        message_encoding="utf-8/backslashreplace")


def close_preserving(fd, first, where):
    if fd is not None:
        try:
            os.close(fd)
        except BaseException as error:
            if first is None:
                first = error
            else:
                try:
                    IO_ERRORS.append(describe(error, where))
                except BaseException:
                    pass
    return first


def sync_directory(path):
    fd, first = None, None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        os.fsync(fd)
    except BaseException as error:
        first = error
    first = close_preserving(fd, first, "directory_close")
    if first is not None:
        raise first


def make_directory(path):
    os.mkdir(path, 0o700)
    sync_directory(path)
    sync_directory(path.parent)


def read_pin(path, cap):
    fd, first, chunks, count = None, None, [], 0
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= cap:
            raise ValueError("bounded regular input")
        while count <= cap:
            block = os.read(fd, min(65536, cap + 1 - count))
            if not block:
                break
            chunks.append(block)
            count += len(block)
        fields = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink,
                            s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        after = os.fstat(fd)
        if fields(before) != fields(after) or count != after.st_size or count > cap:
            raise ValueError("input changed or exceeded complete-read cap")
    except BaseException as error:
        first = error
    first = close_preserving(fd, first, "read_close")
    if first is not None:
        raise first
    raw = b"".join(chunks)
    return raw, {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write_complete(fd, raw):
    remaining = memoryview(raw)
    while remaining:
        count = os.write(fd, remaining)
        if not 0 < count <= len(remaining):
            raise ValueError("invalid short write")
        remaining = remaining[count:]


def write_json(path, value, cap, default=None):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False, default=default) + "\n").encode()
    if len(raw) > cap:
        raise ValueError("complete retained JSON exceeds fixed cap")
    fd, first = None, None
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        write_complete(fd, raw)
        os.fsync(fd)
    except BaseException as error:
        first = error
    first = close_preserving(fd, first, "write_close")
    if first is None:
        try:
            sync_directory(path.parent)
        except BaseException as error:
            first = error
    if first is not None:
        raise first
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def emit_summary(value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False) + "\n").encode()
    if len(raw) > 262144:
        raise ValueError("bounded terminal summary exceeded")
    write_complete(sys.stdout.fileno(), raw)


def main():
    if len(sys.argv) != 2 or not (
            sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        raise ValueError("frozen isolated launch")
    raw, freeze_pin = read_pin(ROOT / "RUN_FREEZE.json", 65536)
    if freeze_pin["sha256"] != sys.argv[1]:
        raise ValueError("freeze mismatch")
    freeze = json.loads(raw)
    if str(ROOT) != freeze["execution_root"]:
        raise ValueError("frozen execution root changed")
    for name in ("RUN_OWNER.py", "RUN_ONCE.py"):
        if read_pin(ROOT / name, 1 << 20)[1] != freeze["files"][name]:
            raise ValueError("launch source mismatch")
    disk = os.statvfs(ROOT)
    if disk.f_bavail * disk.f_frsize < 256 << 20:
        raise ValueError("less than 256 MiB available before finite run")
    directory = ROOT / "transport_v1"
    make_directory(directory)
    argv = [freeze["interpreter"]["path"], "-I", "-S", "-B",
            str(ROOT / "RUN_OWNER.py"), sys.argv[1]]
    write_json(directory / "REQUEST.json", {
        "argv": argv, "operation_key": freeze["operation_key"],
        "wall_seconds": 135, "cleanup_wait_seconds": 5, "cwd": str(ROOT)}, 65536)
    state = {"launch_attempted": False, "launch_returned": False,
             "terminal_known": False, "exit_code": None, "timed_out": False,
             "termination_requested": False, "first_error": None, "secondary_errors": []}
    child, out, err, first = None, None, None, None
    began = time.monotonic_ns()
    try:
        out = os.open(directory / "STDOUT.original",
                      os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        err = os.open(directory / "STDERR.original",
                      os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        sync_directory(directory)
        state["launch_attempted"] = True
        child = subprocess.Popen(argv, cwd=ROOT, stdin=subprocess.DEVNULL,
                                 stdout=out, stderr=err, start_new_session=True)
        state.update(launch_returned=True, pid=child.pid)
        try:
            code = child.wait(timeout=135)
            state.update(exit_code=code, terminal_known=True)
        except subprocess.TimeoutExpired as error:
            state["timed_out"] = True
            first = error
    except BaseException as error:
        first = error
    finally:
        if child is not None and not state["terminal_known"]:
            try:
                code = child.poll()
                if code is None:
                    state["termination_requested"] = True
                    try:
                        os.killpg(child.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                code = child.wait(timeout=5)
                state.update(exit_code=code, terminal_known=True)
            except BaseException as error:
                if first is None:
                    first = error
                else:
                    state["secondary_errors"].append(describe(error, "child_kill_reap"))
        for fd, label in ((out, "stdout"), (err, "stderr")):
            if fd is not None:
                try:
                    os.fsync(fd)
                except BaseException as error:
                    if first is None:
                        first = error
                    else:
                        state["secondary_errors"].append(describe(error, label + "_fsync"))
            first = close_preserving(fd, first, label + "_close")
    state["first_error"] = describe(first, "transport") if first is not None else None
    state["elapsed_ns"] = str(time.monotonic_ns() - began)
    for key, name in (("stdout", "STDOUT.original"), ("stderr", "STDERR.original")):
        try:
            _, pin = read_pin(directory / name, 64 << 20)
            state[key] = {**pin, "complete_after_terminal": state["terminal_known"]}
        except BaseException as error:
            if state["first_error"] is None:
                state["first_error"] = describe(error, key + "_readback")
            else:
                state["secondary_errors"].append(describe(error, key + "_readback"))
    state["io_errors"] = IO_ERRORS
    try:
        write_json(directory / "RESULT.json", state, 65536)
    except BaseException as error:
        state["result_retention_error"] = describe(error, "transport_result_retention")
        if state["first_error"] is None:
            state["first_error"] = state["result_retention_error"]
        else:
            state["secondary_errors"].append(state["result_retention_error"])
    emit_summary(state)
    return 0 if (state["exit_code"] == 0 and state["terminal_known"] and
                 state["first_error"] is None and not IO_ERRORS and
                 not state["secondary_errors"]) else 1


if __name__ == "__main__":
    try:
        code = main()
    except BaseException as error:
        emit_summary({"terminal_known": False, "transport_error": describe(error, "transport_outer"),
                      "io_errors": IO_ERRORS})
        code = 1
    raise SystemExit(code)
