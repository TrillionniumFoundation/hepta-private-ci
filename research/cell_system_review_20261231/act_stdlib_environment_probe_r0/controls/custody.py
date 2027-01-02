"""R1 narrow tree-list cap revision; other original R3 custody functions unchanged."""
import hashlib
import json
import os
from pathlib import Path
import resource
import select
import signal
import stat
import subprocess
import sys
import time

MiB=1<<20
GiB=1<<30

def need(condition, message):
    if not condition:
        raise ValueError(message)

def strict(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    def bad(value):
        raise ValueError("nonfinite JSON: " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)

def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def signature(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)

def read(path, cap=8 * MiB):
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap,
         "bounded regular file: " + str(path))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        need(signature(os.fstat(stream.fileno())) == signature(before),
             "file identity before read")
        raw = stream.read(cap + 1)
        need(len(raw) == before.st_size and
             signature(os.fstat(stream.fileno())) == signature(before),
             "file changed during read")
    need(signature(path.lstat()) == signature(before), "path changed during read")
    return raw

def read_kernel(path, cap=4096):
    """Bound a procfs/cgroup pseudo-file whose st_size may be zero."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        need(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), "ordinary kernel interface")
        raw = stream.read(cap + 1)
    need(len(raw) <= cap, "kernel interface read bound")
    return raw

def write_new(path, raw, cap=8 * MiB):
    path = Path(path)
    need(type(raw) is bytes and len(raw) <= cap, "new file cap")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(read(path, cap) == raw, "new file complete readback")
    return pin(raw)

def save(path, value, cap=8 * MiB):
    return write_new(path, encode(value), cap)

def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def relative(name):
    need(type(name) is str and name and "\\" not in name and "\0" not in name,
         "relative path encoding")
    path = Path(name)
    need(not path.is_absolute() and path.as_posix() == name and
         all(x not in ("", ".", "..") for x in path.parts), "relative path")
    return path

def namespace(root):
    root = Path(root)
    need(stat.S_ISDIR(root.lstat().st_mode), "ordinary root")
    files, directories = set(), set()
    for here, ds, fs in os.walk(root, followlinks=False):
        for name in ds:
            p = Path(here) / name
            need(stat.S_ISDIR(p.lstat().st_mode), "nonordinary directory")
            directories.add(p.relative_to(root).as_posix())
        for name in fs:
            p = Path(here) / name
            need(stat.S_ISREG(p.lstat().st_mode), "nonordinary file")
            files.add(p.relative_to(root).as_posix())
    return files, directories

def check_namespace(root, names):
    files, dirs = namespace(root)
    expected_dirs = set()
    for name in names:
        expected_dirs.update(p.as_posix() for p in relative(name).parents
                             if p != Path("."))
    need(files == set(names) and dirs == expected_dirs, "complete input namespace")

def control_stream_bound(argv, label, cap):
    """Only the two full tracked-tree listings may exceed the ordinary 4 MiB."""
    limit = 4 * MiB
    if label in ("source_base_tree", "compiler_base_tree"):
        need(len(argv) == 7 and Path(argv[0]).name == "git" and
             argv[1] == "-C" and Path(argv[2]).is_absolute() and
             argv[3:6] == ["ls-tree", "-r", "-z"] and
             len(argv[6]) == 40 and
             all(x in "0123456789abcdef" for x in argv[6]),
             "exact bounded full-tree control command")
        limit = 16 * MiB
    need(type(cap) is int and 0 < cap <= limit, "exact per-command stream cap")
    return limit

def run_control(argv, log_root, label, timeout, env=None, cwd=None, cap=65536):
    """One original, file-backed control subprocess; never retry a command.

    pidfd binds its unreaped leader. Timeout cleanup targets only that original
    kernel task; this helper does not claim isolation of arbitrary descendants.
    Native descendants are separately owned by the systemd service cgroup.
    """
    need(type(argv) is list and argv and all(type(x) is str for x in argv),
         "literal command argv")
    need(0 < timeout <= 80 and type(label) is str and
         label.replace("_", "").isalnum(), "control command bounds")
    control_stream_bound(argv, label, cap)
    root = Path(log_root)
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    save(root / (label + ".request.json"),
         {"argv": argv, "cwd": str(cwd) if cwd else None,
          "timeout_seconds": timeout, "stream_cap_each": cap,
          "environment": env, "automatic_retries": 0})
    before = time.monotonic()
    proc, pidfd, error, code, cleanup = None, None, None, None, None
    out_path = root / (label + ".stdout")
    err_path = root / (label + ".stderr")
    with out_path.open("xb") as out, err_path.open("xb") as err:
        try:
            proc = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                    stdout=out, stderr=err, close_fds=True)
            pidfd = os.pidfd_open(proc.pid, 0)
            while proc.poll() is None:
                need(time.monotonic() - before < timeout, "control subprocess timeout")
                need(os.fstat(out.fileno()).st_size <= cap and
                     os.fstat(err.fileno()).st_size <= cap, "control stream cap")
                time.sleep(.02)
            code = proc.returncode
            need(os.fstat(out.fileno()).st_size <= cap and
                 os.fstat(err.fileno()).st_size <= cap, "final control stream cap")
        except BaseException as exc:
            error = {"type": type(exc).__name__, "message": str(exc)}
            if proc is not None and proc.returncode is None:
                try:
                    if pidfd is not None:
                        signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                        cleanup = "original pidfd SIGKILL"
                    else:
                        # Popen has not been polled/reaped; its direct child PID
                        # is still reserved. This is only a pidfd-open failure.
                        proc.kill()
                        cleanup = "unreaped original direct child SIGKILL"
                    code = proc.wait(timeout=3)
                except BaseException as stop_error:
                    cleanup = {"error": type(stop_error).__name__,
                               "message": str(stop_error)}
        finally:
            out.flush()
            err.flush()
            os.fsync(out.fileno())
            os.fsync(err.fileno())
            if pidfd is not None:
                os.close(pidfd)
    stdout, stderr = read(out_path, cap), read(err_path, cap)
    result = {"exit_code": code, "error": error, "cleanup": cleanup,
              "elapsed_seconds": time.monotonic() - before,
              "stdout": pin(stdout), "stderr": pin(stderr),
              "original_pid": proc.pid if proc is not None else None,
              "pidfd_bound": pidfd is not None,
              "original_leader_reaped": proc is not None and proc.returncode is not None,
              "descendant_isolation_qualified": False}
    save(root / (label + ".result.json"), result)
    if error is not None:
        raise RuntimeError("original control command failed: " + label + ": " + str(error))
    return result, stdout, stderr

def pidfd_ready(fd):
    poller = select.poll()
    poller.register(fd, select.POLLIN)
    return bool(poller.poll(0))
