"""Stable file reads and independent, durable snapshots for the NDU oracle gate."""

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import signal
import subprocess


def require(condition, message):
    if not condition:
        raise ValueError(message)


def now():
    return datetime.now(timezone.utc).isoformat()


def digest_file(path):
    return record(path)["sha256"]


def signature(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mode,
            info.st_mtime_ns, info.st_ctime_ns)


def record(path, expected=None, *, raw=False):
    path = Path(path).absolute()
    require(path.resolve(strict=True) == path, "symlink path is not admitted: " + str(path))
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode), "not a regular file: " + str(path))
    digest, parts = hashlib.sha256(), []
    with path.open("rb") as stream:
        require(signature(os.fstat(stream.fileno())) == signature(before), "input changed before open")
        while chunk := stream.read(1 << 20):
            digest.update(chunk)
            if raw:
                parts.append(chunk)
        require(signature(os.fstat(stream.fileno())) == signature(before) == signature(path.lstat()),
                "input changed while reading: " + str(path))
    result = {"path": str(path), "bytes": before.st_size, "sha256": digest.hexdigest(),
              "mode": stat.S_IMODE(before.st_mode), "device": before.st_dev,
              "inode": before.st_ino, "nlink": before.st_nlink}
    if expected is not None:
        require(re.fullmatch(r"[0-9a-f]{64}", expected) and result["sha256"] == expected,
                "input SHA256 differs: " + str(path))
    return (result, b"".join(parts)) if raw else result


def sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def save(path, value):
    path = Path(path)
    data = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    sync_directory(path.parent)
    return record(path)


def copy_frozen(source, destination, expected=None):
    source, destination = Path(source).absolute(), Path(destination).absolute()
    before = record(source, expected)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as original, destination.open("xb") as frozen:
        for chunk in iter(lambda: original.read(1 << 20), b""):
            frozen.write(chunk)
        frozen.flush()
        os.fsync(frozen.fileno())
    destination.chmod(0o555 if source.stat().st_mode & 0o111 else 0o444)
    with destination.open("rb") as frozen:
        os.fsync(frozen.fileno())
    after = record(source, before["sha256"])
    copied = record(destination, before["sha256"])
    require(before == after and copied["nlink"] == 1
            and (before["device"], before["inode"]) != (copied["device"], copied["inode"]),
            "snapshot source changed or the copy is not an independent inode")
    sync_directory(destination.parent)
    return {"source": str(source), "frozen": str(destination), "sha256": copied["sha256"],
            "bytes": copied["bytes"], "source_identity": before, "frozen_identity": copied,
            "independent_inode": True}


def read_json(path, expected=None):
    proof, data = record(path, expected, raw=True)
    return json.loads(data), proof


def recheck(proofs):
    for proof in proofs:
        actual = record(proof["path"], proof["sha256"])
        require(actual == proof, "input identity changed: " + proof["path"])
    return {"files": len(proofs), "bytes_and_inode_unchanged": True}


def execute(label, command, output, report, env, *, cwd=None, stdin=None, timeout=180):
    """Keep both original streams and terminal status, including timeout cleanup."""
    actual_cwd = output if cwd is None else Path(cwd)
    row = {"label": label, "command": list(map(str, command)), "cwd": str(actual_cwd),
           "started_utc": now(), "timeout_seconds": timeout, "timed_out": False,
           "returncode": None, "process_group_signals": [], "cleanup_errors": []}
    report["commands"].append(row)
    stdout, stderr = output / (label + ".stdout"), output / (label + ".stderr")
    process, failure = None, None
    try:
        with stdout.open("xb") as out, stderr.open("xb") as err:
            source = Path(stdin).open("rb") if stdin else subprocess.DEVNULL
            try:
                process = subprocess.Popen(command, cwd=actual_cwd, env=env, stdin=source,
                                           stdout=out, stderr=err, start_new_session=True)
                row["pid"] = process.pid
                try:
                    row["returncode"] = process.wait(timeout=timeout)
                except subprocess.TimeoutExpired as error:
                    row["timed_out"] = True
                    failure = error
            finally:
                if stdin:
                    source.close()
                if process is not None:
                    # The PGID is the new child's PID. The parent has no member
                    # in it; unrelated host tasks are never signalled.
                    try:
                        for number in (signal.SIGTERM, signal.SIGKILL):
                            try:
                                os.killpg(process.pid, 0)
                                os.killpg(process.pid, number)
                            except ProcessLookupError:
                                break
                            row["process_group_signals"].append(int(number))
                            if number == signal.SIGTERM:
                                try:
                                    process.wait(timeout=3)
                                except subprocess.TimeoutExpired:
                                    pass
                    except BaseException as error:
                        row["cleanup_errors"].append(repr(error))
                    try:
                        row["returncode"] = process.wait(timeout=5)
                    except BaseException as error:
                        row["cleanup_errors"].append(repr(error))
                for stream in (out, err):
                    try:
                        stream.flush()
                        os.fsync(stream.fileno())
                    except BaseException as error:
                        row["cleanup_errors"].append(repr(error))
    except BaseException as error:
        failure = error
    finally:
        row["finished_utc"] = now()
        row["stream_errors"] = []
        for key, path in (("stdout", stdout), ("stderr", stderr)):
            try:
                row[key] = record(path)
            except BaseException as error:
                row["stream_errors"].append({"stream": key, "error": repr(error)})
        if failure is not None:
            row["error"] = repr(failure)
        row["passed"] = (failure is None and row["returncode"] == 0
                         and not row["timed_out"] and not row["stream_errors"]
                         and not row["process_group_signals"] and not row["cleanup_errors"])
        save(output / (label + ".command.json"), row)
    require(row["passed"], "actual command failed: " + label)
    return row
