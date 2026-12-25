"""Bounded immutable reads and a fail-closed no-science audit boundary."""
import hashlib
import json
import os
import pathlib
import stat
import sys
import time

INVENTORY = {}
WALL_LIMIT_NS = 180_000_000_000
START_NS = time.monotonic_ns()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checked_path(value):
    path = pathlib.Path(value)
    require(path.is_absolute() and ".." not in path.parts, "absolute normalized path")
    require(all(not p.is_symlink() for p in (path, *path.parents)), "no symlink components")
    return path


def read(path, cap=128 * 1024 * 1024):
    require(time.monotonic_ns() - START_NS < WALL_LIMIT_NS, "cold-check wall budget")
    path = checked_path(path)
    require("sealed" not in path.parts, "E payload is outside cold-check scope")
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and 0 <= before.st_size <= cap, "bounded independent regular file")
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(len(raw) == before.st_size and identity(before) == identity(after), "stable complete read")
    record = {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    require(str(path) not in INVENTORY or INVENTORY[str(path)] == record, "original bytes changed")
    INVENTORY[str(path)] = record
    return raw


def pin(path, cap=128 * 1024 * 1024):
    read(path, cap)
    return dict(INVENTORY[str(pathlib.Path(path))])


def pinned(record, cap=128 * 1024 * 1024):
    require(type(record) is dict and set(record) == {"path", "bytes", "sha256"}, "complete FilePin")
    require(type(record["bytes"]) is int and 0 <= record["bytes"] <= cap, "FilePin size bound")
    raw = read(record["path"], cap)
    require(INVENTORY[record["path"]] == record, "literal original FilePin identity")
    return raw


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def document(record, cap=4 * 1024 * 1024):
    return decode(pinned(record, cap))


def file_document(path, cap=4 * 1024 * 1024):
    return decode(read(path, cap))


def source_members(root, manifest):
    paths = set()
    for row in manifest["files"]:
        relative = pathlib.PurePosixPath(row["path"])
        require(not relative.is_absolute() and ".." not in relative.parts
                and row["path"] not in paths, "unique contained frozen source")
        pinned({"path": str(root.joinpath(*relative.parts)), "bytes": row["bytes"],
                "sha256": row["sha256"]}, 16 * 1024 * 1024)
        paths.add(row["path"])
    return paths


def install_boundary(output):
    """No process/native/network execution; writes confined to a fresh report root."""
    def audit(event, args):
        if event.startswith(("subprocess.", "socket.", "ctypes.dlopen")) or event in {
                "os.system", "os.exec", "os.posix_spawn", "os.fork", "os.forkpty"}:
            raise ValueError("cold checker forbids execution event: " + event)
        if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
            path = pathlib.Path(os.fsdecode(args[0])).absolute()
            require("sealed" not in path.parts, "cold checker never opens E payload")
            mode, flags = args[1], args[2]
            writing = bool(mode and any(c in mode for c in "wax+")) or bool(
                flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            if writing:
                require(path.is_relative_to(output), "original files are immutable")
        if event in {"os.remove", "os.rename", "os.rmdir", "os.link", "os.symlink",
                     "os.truncate", "os.chmod", "os.chown", "os.utime"}:
            raise ValueError("cold checker forbids original mutation: " + event)
        if event == "os.mkdir":
            require(pathlib.Path(args[0]).absolute().is_relative_to(output), "report root only")
    sys.addaudithook(audit)


def write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False) + "\n").encode()
    require(len(raw) <= 8 * 1024 * 1024, "bounded cold report")
    with checked_path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(path, 8 * 1024 * 1024)
