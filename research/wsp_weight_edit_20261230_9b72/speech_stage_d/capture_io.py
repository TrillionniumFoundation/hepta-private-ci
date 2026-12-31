"""Bounded original-file custody and create-only private capture artifacts."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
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


def safe_relative(value):
    p = PurePosixPath(value)
    require(bool(p.parts) and not p.is_absolute() and ".." not in p.parts
            and "\\" not in value, "fixed relative path")
    return p


def read_exact(path, expected, label, maximum=4 * 1024 ** 2):
    path = Path(path)
    require(path.resolve() == path and 0 < expected["bytes"] <= maximum,
            "regular pinned path and byte cap")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_size == expected["bytes"],
                "exact regular file size")
        pieces, left = [], expected["bytes"] + 1
        while left:
            part = os.read(fd, min(left, 1024 ** 2))
            if not part:
                break
            pieces.append(part)
            left -= len(part)
        raw = b"".join(pieces)
        after = os.fstat(fd)
    finally:
        os.close(fd)
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode)
    require(stamp(before) == stamp(after) == stamp(path.stat()), "original identity changed during read")
    require(pin(raw) == {k: expected[k] for k in ("bytes", "sha256")}, "fixed byte/SHA mismatch")
    return raw, {"path_label": label, **pin(raw), "mode": stat.S_IMODE(after.st_mode),
                 "version": ":".join(map(str, stamp(after)[:5]))}


def original_path(inputs, relative):
    return Path(inputs["original_root"]) / safe_relative(relative)


def read_original(inputs, row):
    return read_exact(original_path(inputs, row["relative_path"]), row, row["relative_path"])


def load_json(inputs, row):
    return json.loads(read_original(inputs, row)[0])


def inventory(inputs):
    rows = list(inputs["original_files"])
    rows += [{**r, "relative_path": "science_repo/" + r["relative_path"]}
             for r in inputs["source_files"]]
    result = {}
    for row in rows:
        key = row["relative_path"]
        require(key not in result, "unique original identity")
        result[key] = read_original(inputs, row)[1]
    for key in ("interpreter", "launcher"):
        row = inputs[key]
        _, result[key] = read_exact(row["resolved_path"], row, key, 16 * 1024 ** 2)
    require(len(result) == inputs["original_identity_count"], "fixed original inventory count")
    return result


def tensor_bytes(torch, value):
    require(value.device.type == "cpu", "CPU tensor bytes")
    return value.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()


def tensor_identity(torch, value):
    return {"shape": list(value.shape), "dtype": str(value.dtype), "device": str(value.device),
            "sha256": hashlib.sha256(tensor_bytes(torch, value)).hexdigest()}


def cgroup_observation():
    row = next((s for s in Path("/proc/self/cgroup").read_text().splitlines()
                if s.startswith("0::")), None)
    require(row is not None, "self cgroup v2")
    root = Path("/sys/fs/cgroup") / row[3:].lstrip("/")
    require(str(os.getpid()) in (root / "cgroup.procs").read_text().split(), "self cgroup membership")
    values = {key: (root / key).read_text().strip()
              for key in ("memory.max", "memory.peak", "memory.events", "cpu.max")}
    require(values["memory.max"] == str(2 * 1024 ** 3), "exact 2 GiB measured memory cap")
    quota, period = values["cpu.max"].split()
    require(quota != "max" and int(quota) == int(period), "exact one CPU measured quota")
    require(list(os.sched_getaffinity(0)) == [0] and os.getpriority(os.PRIO_PROCESS, 0) == 15,
            "original one-CPU affinity and nice 15")
    values.update(affinity=[0], nice=15)
    return values


class Output:
    def __init__(self, path, started):
        self.root, self.started = Path(path), started
        require(self.root.parent.resolve() == self.root.parent and self.root.parent.is_dir()
                and not self.root.exists(), "new task output only")
        require(shutil.disk_usage(self.root.parent).free >= 128 * 1024 ** 2, "128 MiB free output space")
        self.root.mkdir(mode=0o700)
        self.private = self.root / "private"
        self.private.mkdir(mode=0o700)
        self.progress = (self.root / "PROGRESS.public.ndjson").open("xb")
        os.chmod(self.root / "PROGRESS.public.ndjson", 0o600)
        self.private_bytes, self.public_bytes, self.events = 0, 0, 0

    def guard(self):
        require(time.monotonic() - self.started < 150, "fixed 150-second activity deadline")

    def event(self, name, value):
        self.guard()
        raw = encode({"index": self.events, "phase": name,
                      "elapsed_seconds": time.monotonic() - self.started, "payload": value})
        require(self.events < 128 and len(raw) <= 32768 and self.public_bytes + len(raw) <= 4 * 1024 ** 2,
                "bounded public progress")
        require(self.progress.write(raw) == len(raw), "complete progress write")
        self.progress.flush()
        os.fsync(self.progress.fileno())
        self.public_bytes += len(raw)
        self.events += 1

    def new_bytes(self, name, raw, private):
        require(Path(name).name == name and len(raw) <= 8 * 1024 ** 2, "bounded flat artifact")
        count, cap = (self.private_bytes, 64 * 1024 ** 2) if private else (self.public_bytes, 4 * 1024 ** 2)
        require(count + len(raw) <= cap, "total private/public byte cap")
        directory = self.private if private else self.root
        path = directory / name
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as stream:
            require(stream.write(raw) == len(raw), "complete artifact write")
            stream.flush()
            os.fsync(stream.fileno())
        dfd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
        identity = pin(raw)
        read_exact(path, identity, name, 8 * 1024 ** 2)
        if private:
            self.private_bytes += len(raw)
        else:
            self.public_bytes += len(raw)
        return {"file": name, **identity}

    def close(self):
        self.progress.close()
