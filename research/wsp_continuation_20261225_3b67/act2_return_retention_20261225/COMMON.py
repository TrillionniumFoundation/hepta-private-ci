"""Shared bounded file, identity and resource checks; no model or HIA imports."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys


def need(condition, message):
    if not condition:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def read(path, expected=None, cap=8 * 1024 * 1024):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical absolute source path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
             before.st_uid in (0, os.getuid()) and not before.st_mode & 0o022 and
             before.st_size <= cap, "bounded ordinary owned source")
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    need(len(raw) <= cap and all(getattr(before, key) == getattr(after, key) for key in
         ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")), "source changed during read")
    if expected is not None:
        need(pin(raw) == expected, "source pin differs: " + path.name)
    return raw


def write(path, value, cap=8 * 1024 * 1024):
    raw = value if isinstance(value, bytes) else (
        json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    need(len(raw) <= cap, "bounded artifact")
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)


def protocol(here, path, expected_sha256):
    need(Path(path).resolve(strict=True) == here / "PROTOCOL.json", "protocol co-location")
    raw = read(path)
    need(type(expected_sha256) is str and re.fullmatch("[0-9a-f]{64}", expected_sha256) and
         pin(raw)["sha256"] == expected_sha256, "explicit launch protocol identity")
    p = json.loads(raw)
    need(p["schema"] == "hepta.act2-b-cache-qualification-protocol.v1" and
         p["status"] == "frozen_not_run" and Path(p["root"]) == here, "frozen B-only protocol")
    return p, raw


def check_sources(here, p):
    identities = {}
    for name, identity in p["new_sources"].items():
        rel = Path(name)
        need(not rel.is_absolute() and ".." not in rel.parts and "\\" not in name,
             "relative frozen source")
        identities[name] = pin(read(here / rel, identity))
    return identities


def input_bytes(p):
    return {name: read(item["path"], {key: item[key] for key in ("bytes", "sha256")})
            for name, item in p["inputs"].items()}


def check_inputs(p):
    return {name: pin(raw) for name, raw in input_bytes(p).items()}


def resource_readback(expected, disk):
    mem = {line.split(":", 1)[0]: int(line.split()[1]) * 1024
           for line in Path("/proc/meminfo").read_text().splitlines() if ":" in line}
    space = os.statvfs(disk)
    free = space.f_bavail * space.f_frsize
    need(mem["MemAvailable"] >= expected["minimum_host_memory_bytes"] and
         free >= expected["minimum_task_disk_free_bytes"], "fixed resource preflight")
    rows = Path("/proc/self/cgroup").read_text().splitlines()
    unified = [row[3:] for row in rows if row.startswith("0::")]
    need(len(unified) == 1 and unified[0].startswith("/"), "one unified cgroup path")
    base = Path("/sys/fs/cgroup")
    current = base / unified[0].lstrip("/")
    need(current.resolve(strict=True) == current and
         str(os.getpid()) in (current / "cgroup.procs").read_text().split(), "actual self cgroup membership")
    ancestors = []
    point = current
    while True:
        item = {"path": str(point)}
        for name in ("memory.max", "cpu.max"):
            item[name] = (point / name).read_text().strip() if (point / name).is_file() else None
        ancestors.append(item)
        if point == base:
            break
        need(base in point.parents, "cgroup ancestry")
        point = point.parent
    own = [item for item in ancestors if re.fullmatch(
        r"hepta-runtime-job-[0-9a-f-]+\.service", Path(item["path"]).name)]
    need(len(own) == 1, "one actual durable job cgroup")
    own = own[0]
    need(own["memory.max"] == str(expected["memory_max_bytes"]), "actual task memory cgroup limit")
    quota, period = own["cpu.max"].split()
    need(quota != "max" and int(quota) * 100 ==
         expected["cpu_quota_percent"] * int(period), "actual task CPU cgroup limit")
    need(os.getpriority(os.PRIO_PROCESS, 0) == expected["nice"], "actual task nice")
    return {"MemAvailable_bytes": mem["MemAvailable"], "task_disk_available_bytes": free,
            "pid": os.getpid(), "self_cgroup": unified[0], "task_cgroup": own,
            "ancestor_limits": ancestors, "nice": os.getpriority(os.PRIO_PROCESS, 0),
            "ancestor_limits_may_be_stricter": True}


def artifact_bytes(root):
    return sum(path.stat().st_size for path in Path(root).rglob("*") if path.is_file())
