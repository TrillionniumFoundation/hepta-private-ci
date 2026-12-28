#!/usr/bin/env python3
"""Original-byte and natural owned-command collection for native-owner gates."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

def digest(data):
    return hashlib.sha256(data).hexdigest()

def write_bytes(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as output:
        output.write(data)
        output.flush()
        os.fsync(output.fileno())

def write_json(path, value):
    write_bytes(path, (json.dumps(value, indent=2, sort_keys=True) + "\n").encode())

def read_regular(path, *, single_link=True):
    path = Path(path)
    before = path.lstat()
    if path.is_symlink() or not path.is_file() or (single_link and before.st_nlink != 1):
        raise ValueError("regular single-link file required: " + str(path))
    raw = path.read_bytes()
    after = path.lstat()
    fields = lambda v: (v.st_dev, v.st_ino, v.st_size, v.st_mtime_ns, v.st_ctime_ns)
    if fields(before) != fields(after) or len(raw) != after.st_size:
        raise ValueError("file changed during original read: " + str(path))
    row = {"path": str(path), "bytes": len(raw), "sha256": digest(raw),
           "device": after.st_dev, "inode": after.st_ino, "link_count": after.st_nlink,
           "mtime_ns": after.st_mtime_ns, "ctime_ns": after.st_ctime_ns}
    return raw, row

def record(path):
    return read_regular(path)[1]

def checked_file(path, expected):
    raw, row = read_regular(path)
    if (row["bytes"], row["sha256"]) != (expected["bytes"], expected["sha256"]):
        raise ValueError("frozen bytes differ: " + str(path))
    return raw

def natural_command(argv, cwd, env_overrides, directory):
    """Do not signal Rust or Bazel commands. Wait for this owned child naturally."""
    directory = Path(directory)
    directory.mkdir(exist_ok=False)
    start = {"argv": list(argv), "cwd": str(cwd), "environment_overrides": env_overrides,
             "started_unix_ns": time.time_ns(), "timeout_seconds": None,
             "automatic_retry": False, "signals": [],
             "usage_scope": "actual kernel wait4 result for the owned command and kernel-accounted children; no daemon or orphan-tail claim"}
    process = None
    streams = []
    errors = []
    waited = False
    usage = None
    status = None
    attempted = False
    start_ns = None
    end_ns = None
    end_wall = None

    def error(phase, exc):
        item = {"phase": phase, "type": type(exc).__name__, "message": str(exc),
                "traceback": "".join(traceback.format_exception(exc))}
        errors.append(item)
        try:
            print(json.dumps({"native_owner_collection_error": item,
                              "owned_pid": process.pid if process is not None else None}),
                  file=sys.stderr, flush=True)
        except BaseException:
            pass

    def wait_naturally():
        nonlocal waited, usage, status, end_ns, end_wall
        while True:
            try:
                pid, observed_status, observed_usage = os.wait4(process.pid, 0)
                break
            except InterruptedError:
                continue
        if pid != process.pid:
            raise RuntimeError("wait4 returned another identity")
        waited = True
        status = observed_status
        usage = observed_usage
        process.returncode = os.waitstatus_to_exitcode(status)
        end_ns = time.monotonic_ns()
        end_wall = time.time_ns()

    phase = "start-record"
    try:
        write_json(directory / "command.start.json", start)
        start_ns = time.monotonic_ns()
        phase = "log-open"
        stdout = (directory / "stdout.log").open("xb")
        streams.append(stdout)
        stderr = (directory / "stderr.log").open("xb")
        streams.append(stderr)
        environment = os.environ.copy()
        environment.update(env_overrides)
        phase = "launch"
        attempted = True
        process = subprocess.Popen(argv, cwd=cwd, env=environment,
                                   stdout=stdout, stderr=stderr, start_new_session=True)
        phase = "owned-identity"
        write_json(directory / "child.json", {"pid": process.pid, "new_session": True})
        phase = "wait4"
        wait_naturally()
    except BaseException as exc:
        error(phase, exc)
    finally:
        # Never equate a failed local receipt with termination of the command.
        # A returned Child remains ours until natural wait4 or an explicit unknown.
        if process is not None and not waited:
            try:
                wait_naturally()
            except BaseException as exc:
                error("natural-wait-unresolved", exc)
        for stream in streams:
            try:
                stream.flush()
                os.fsync(stream.fileno())
            except BaseException as exc:
                error("log-sync", exc)
            finally:
                try:
                    stream.close()
                except BaseException as exc:
                    error("log-close", exc)
    logs = {}
    for stream in ("stdout", "stderr"):
        try:
            path = directory / (stream + ".log")
            logs[stream] = record(path) if path.is_file() else None
        except BaseException as exc:
            error("log-binding", exc)
            logs[stream] = None
    result = {**start, "pid": process.pid if process is not None else None,
              "launch_attempted": attempted, "terminal_confirmed": waited,
              "raw_wait_status": status, "ended_unix_ns": end_wall,
              "elapsed_wall_ns": end_ns - start_ns if end_ns is not None and start_ns is not None else None,
              "unresolved_partial_wall_ns": time.monotonic_ns() - start_ns if start_ns is not None and not waited else None,
              "exit_code": process.returncode if process is not None and waited else None,
              "child_user_cpu_seconds": usage.ru_utime if usage is not None else None,
              "child_system_cpu_seconds": usage.ru_stime if usage is not None else None,
              "child_maxrss_kernel_raw": usage.ru_maxrss if usage is not None else None,
              "maxrss_units": "host wait4 raw units; no normalization or allocation",
              "infrastructure_errors": errors,
              "descendant_termination_established": False,
              "full_lifecycle_cost_complete": False, **logs}
    try:
        write_json(directory / "command.finish.json", result)
    except BaseException as exc:
        error("terminal-publication", exc)
        result["terminal_receipt_saved"] = False
    else:
        result["terminal_receipt_saved"] = True
    return result

def command_passed(result):
    return (result["terminal_confirmed"] and result["exit_code"] == 0
            and result["terminal_receipt_saved"] and not result["infrastructure_errors"])

def copy_executable(source, destination):
    source = Path(source)
    if not os.access(source, os.X_OK):
        raise ValueError("actual executable missing: " + str(source))
    raw, original = read_regular(source, single_link=False)
    write_bytes(destination, raw)
    Path(destination).chmod(0o500)
    return {"original": original, "retained": record(destination)}

def unique_json(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            if key in value:
                raise ValueError("duplicate JSON key")
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=pairs)
