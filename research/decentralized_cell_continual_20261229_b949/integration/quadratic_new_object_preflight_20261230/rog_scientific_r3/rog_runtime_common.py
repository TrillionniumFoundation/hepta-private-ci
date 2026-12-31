"""Bounded file and Linux observation helpers for one explicit ROG object."""
import hashlib
import json
import os
from pathlib import Path
import stat


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique_json(raw):
    def pairs(rows):
        out = {}
        for key, value in rows:
            require(key not in out, "duplicate JSON key")
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: require(False, "nonfinite JSON"))


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def file_identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns,
            info.st_ctime_ns, info.st_mode, info.st_nlink)


def read_regular(path, maximum, *, expected=None, retain=True, check=lambda: None):
    path = Path(path)
    require(path.is_absolute() and path.resolve() == path, "unredirected absolute file required")
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and 0 <= before.st_size <= maximum, "regular single-link bounded file required")
        digest, blocks, count = hashlib.sha256(), [], 0
        while count <= before.st_size:
            check()
            block = os.read(fd, min(1 << 20, before.st_size + 1 - count))
            if not block:
                break
            count += len(block)
            digest.update(block)
            if retain:
                blocks.append(block)
        require(count == before.st_size and file_identity(before) == file_identity(os.fstat(fd))
                == file_identity(path.lstat()), "file changed during bounded read")
    finally:
        os.close(fd)
    row = {"bytes": count, "sha256": digest.hexdigest()}
    if expected is not None:
        require(row == {k: expected[k] for k in ("bytes", "sha256")}, "file identity differs")
    return (b"".join(blocks) if retain else None), row


def write_new(path, raw):
    path = Path(path)
    require(path.parent.resolve() == path.parent and len(raw) <= 4 << 20,
            "bounded unredirected output required")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"file": path.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write_json_new(path, value):
    return write_new(path, canonical(value))


def proc_identity(pid, boot_id):
    try:
        raw = Path(f"/proc/{pid}/stat").read_text()
    except (FileNotFoundError, ProcessLookupError):
        return None
    fields = raw.rsplit(")", 1)[1].split()
    return {"pid": int(pid), "state": fields[0], "ppid": int(fields[1]),
            "pgrp": int(fields[2]), "session": int(fields[3]),
            "start_ticks": int(fields[19]), "boot_id": boot_id}


def same_process(first, second):
    return second is not None and all(first[k] == second[k]
                                     for k in ("pid", "start_ticks", "boot_id"))


def group_members(group, boot_id):
    members, count = [], 0
    for path in Path("/proc").iterdir():
        if not path.name.isdigit():
            continue
        count += 1
        require(count <= 65536, "process observation enumeration bound")
        row = proc_identity(int(path.name), boot_id)
        if row is not None and row["pgrp"] == group:
            members.append(row)
            require(len(members) <= 64, "owned process group bound")
    return sorted(members, key=lambda row: row["pid"])


def cgroup_observation():
    rows = Path("/proc/self/cgroup").read_text().splitlines()
    paths = [row[3:] for row in rows if row.startswith("0::")]
    require(len(paths) == 1 and ".." not in Path(paths[0]).parts,
            "one observed cgroup v2 path required")
    root = Path("/sys/fs/cgroup") / paths[0].lstrip("/")
    return {"cgroup": str(root), "cpu_max": (root / "cpu.max").read_text().strip(),
            "memory_max": (root / "memory.max").read_text().strip(),
            "nice": os.nice(0), "affinity": sorted(os.sched_getaffinity(0))}


def require_cgroup(observed, memory_bytes):
    quota, period = observed["cpu_max"].split()
    require(quota != "max" and int(quota) == 2 * int(period)
            and int(observed["memory_max"]) == memory_bytes and observed["nice"] >= 15,
            "actual H CPU200/MemoryMax/nice contract differs")


def require_same_environment_rows(declared, observed):
    def ordered(rows):
        require(isinstance(rows, list) and all(isinstance(row, dict)
                and type(row.get("path")) is str for row in rows), "environment row path differs")
        paths = [row["path"] for row in rows]
        require(len(set(paths)) == len(paths), "duplicate environment path")
        return sorted(rows, key=lambda row: row["path"])
    require(ordered(declared) == ordered(observed), "environment bytes or namespace changed")


def verify_environment(venv, manifest_path, manifest_pin, check):
    venv = Path(venv)
    require(venv.resolve() == venv, "unredirected venv required")
    raw, pin = read_regular(manifest_path, 4 << 20, expected=manifest_pin, check=check)
    declared = unique_json(raw)
    require(isinstance(declared, list) and len(declared) == 16672, "exact environment roster required")
    observed, total = [], 0
    for directory, directories, files in os.walk(venv, followlinks=False):
        check()
        for name in sorted(directories + files):
            path = Path(directory) / name
            relative = path.relative_to(venv).as_posix()
            if path.is_symlink():
                observed.append({"path": relative, "symlink": os.readlink(path)})
            elif path.is_file():
                _, row = read_regular(path, 512 << 20, retain=False, check=check)
                total += row["bytes"]
                observed.append({"path": relative, **row})
            elif not path.is_dir():
                raise ValueError("special environment file")
            require(len(observed) <= 16672 and total <= 2 << 30, "environment read bound")
    require_same_environment_rows(declared, observed)
    return {"manifest": pin, "entries": len(observed), "regular_bytes": total,
            "all_installed_file_bytes_match": True}
