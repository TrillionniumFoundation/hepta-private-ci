"""Bounded read-only custody and create-only public result output for stage B."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import time


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False,
                       separators=(",", ":")) + "\n").encode()


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read_pinned(row):
    path = Path(row["path"])
    require(path.is_absolute() and path.resolve() == path
            and 0 < row["bytes"] <= 16 * 1024 ** 2, "fixed regular input path and cap")
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_size == row["bytes"],
                "original regular file size")
        pieces, left = [], row["bytes"] + 1
        while left:
            part = os.read(descriptor, min(left, 1024 ** 2))
            if not part:
                break
            pieces.append(part)
            left -= len(part)
        raw, after = b"".join(pieces), os.fstat(descriptor)
    finally:
        os.close(descriptor)
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode)
    require(stamp(before) == stamp(after) == stamp(path.stat()), "input changed during read")
    identity = {**pin(raw), "version": ":".join(map(str, stamp(after)[:5])),
                "mode": stat.S_IMODE(after.st_mode)}
    for key in ("bytes", "sha256", "version", "mode"):
        if key in row:
            require(row[key] == identity[key], "bound input identity mismatch: " + row["label"])
    return raw, identity


def inventory(rows):
    result = {}
    for row in rows:
        require(row["label"] not in result, "unique pinned input labels")
        result[row["label"]] = read_pinned(row)[1]
    return result


def cgroup_observation():
    row = next((s for s in Path("/proc/self/cgroup").read_text().splitlines()
                if s.startswith("0::")), None)
    require(row is not None, "self cgroup v2")
    root = Path("/sys/fs/cgroup") / row[3:].lstrip("/")
    require(str(os.getpid()) in (root / "cgroup.procs").read_text().split(), "self cgroup membership")
    result = {key: (root / key).read_text().strip()
              for key in ("memory.max", "memory.peak", "memory.events", "cpu.max")}
    require(result["memory.max"] == str(1024 ** 3), "actual fixed 1 GiB cgroup cap")
    quota, period = result["cpu.max"].split()
    require(quota != "max" and int(quota) == int(period), "actual one CPU quota")
    require(list(os.sched_getaffinity(0)) == [0]
            and os.getpriority(os.PRIO_PROCESS, 0) == 15, "CPU 0 and nice 15")
    return {**result, "affinity": [0], "nice": 15}


class Output:
    def __init__(self, root, started):
        self.root, self.started = Path(root), started
        require(self.root.parent.resolve() == self.root.parent and self.root.parent.is_dir()
                and not self.root.exists(), "new task output only")
        require(shutil.disk_usage(self.root.parent).free >= 128 * 1024 ** 2, "128 MiB free output space")
        self.root.mkdir(mode=0o700)
        self.progress = (self.root / "PROGRESS.public.ndjson").open("xb")
        os.chmod(self.root / "PROGRESS.public.ndjson", 0o600)
        self.total_bytes, self.events = 0, 0

    def guard(self):
        require(time.monotonic() - self.started < 300, "fixed 300-second activity deadline")

    def event(self, phase, payload):
        self.guard()
        raw = encode({"index": self.events, "phase": phase,
                      "elapsed_seconds": time.monotonic() - self.started, "payload": payload})
        require(self.events < 512 and len(raw) <= 1024 ** 2
                and self.total_bytes + len(raw) <= 32 * 1024 ** 2, "public progress cap")
        require(self.progress.write(raw) == len(raw), "complete progress write")
        self.progress.flush()
        os.fsync(self.progress.fileno())
        self.events += 1
        self.total_bytes += len(raw)

    def write(self, name, data):
        raw = encode(data)
        require(Path(name).name == name and len(raw) <= 16 * 1024 ** 2
                and self.total_bytes + len(raw) <= 32 * 1024 ** 2, "result output cap")
        target = self.root / name
        descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            require(stream.write(raw) == len(raw), "complete result write")
            stream.flush()
            os.fsync(stream.fileno())
        directory = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        row = {"path": str(target), "label": name, **pin(raw)}
        read_pinned(row)
        self.total_bytes += len(raw)
        return {"file": name, **pin(raw)}

    def close(self):
        self.progress.close()
