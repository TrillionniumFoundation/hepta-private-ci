"""Small, exclusive-write evidence helpers; no scientific work on import."""

import datetime
import hashlib
import json
import os
import platform
import resource
import sys
import time
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (
        json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True, allow_nan=False)
        + "\n"
    ).encode()


def compact(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode()


def sha(path):
    return digest(Path(path).read_bytes())


def write_bytes(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def write(path, value):
    write_bytes(path, encoded(value))


def read(path):
    return json.loads(Path(path).read_bytes())


def pinned(path, expected):
    raw = Path(path).read_bytes()
    require(digest(raw) == expected, "external/file pin differs: " + str(path))
    return json.loads(raw)


def file_row(root, path):
    path, root = Path(path).resolve(), Path(root).resolve()
    require(path.is_relative_to(root) and path.is_file(), "artifact outside root")
    raw = path.read_bytes()
    return {
        "path": str(path.relative_to(root)),
        "bytes": len(raw),
        "sha256": digest(raw),
    }


def list_files(root, excluded=()):
    root = Path(root)
    return [
        file_row(root, path)
        for path in sorted(root.rglob("*"))
        if path.is_file() and str(path.relative_to(root)) not in excluded
    ]


def verify_files(root, records):
    root = Path(root).resolve()
    require(
        len({row["path"] for row in records}) == len(records), "duplicate artifact path"
    )
    for row in records:
        path = (root / row["path"]).resolve()
        require(
            path.is_relative_to(root) and file_row(root, path) == row,
            "artifact bytes differ: " + row["path"],
        )


def bump(cost, key, amount=1):
    require(type(amount) is int and amount >= 0, "nonnegative integer cost")
    cost[key] = cost.get(key, 0) + amount


def add_cost(destination, source):
    for key, value in source.items():
        bump(destination, key, value)


def clock():
    usage = resource.getrusage(resource.RUSAGE_SELF)
    return {
        "utc": datetime.datetime.now(datetime.UTC).isoformat(),
        "wall": time.perf_counter_ns(),
        "cpu": time.process_time_ns(),
        "user": usage.ru_utime,
        "system": usage.ru_stime,
    }


def elapsed(start):
    end = clock()
    return {
        "started_utc": start["utc"],
        "ended_utc": end["utc"],
        "wall_ns": end["wall"] - start["wall"],
        "process_cpu_ns": end["cpu"] - start["cpu"],
        "user_cpu_seconds": end["user"] - start["user"],
        "system_cpu_seconds": end["system"] - start["system"],
    }


def versions():
    return {
        "python": sys.version,
        "executable": sys.executable,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "pid": os.getpid(),
        "optimize": sys.flags.optimize,
    }


def append(stream, value):
    stream.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")
    stream.flush()
    os.fsync(stream.fileno())
