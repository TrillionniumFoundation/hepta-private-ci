"""Pinned read-only old evidence plus one fresh cold-report directory.
No numerical package/native loader or process capabilities; not an OS sandbox.
"""
import hashlib
import json
import os
import pathlib
import stat
import sys

READS = {}


def require(value, message):
    if not value:
        raise ValueError(message)


def checked_path(path):
    value = pathlib.Path(path)
    require(value.is_absolute() and ".." not in value.parts, "absolute contained path")
    for node in (value, *value.parents):
        if node.exists() or node.is_symlink():
            require(not node.is_symlink(), "symlink disallowed: " + str(node))
    return value


def sealed(path):
    p = pathlib.Path(path)
    return ("sealed" in p.parts or p.name in ("E", "V1", "V2")
            or p.name.startswith(("E.", "V1.labels", "V2.labels", "V1.inputs", "V2.inputs")))


def read(path, limit=8 * 1024 * 1024):
    path = checked_path(path)
    require(not sealed(path), "held-out payload read denied")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and 0 <= before.st_size <= limit, "bounded singly-linked regular original")
        blocks, remaining = [], limit + 1
        while remaining:
            block = os.read(fd, min(65536, remaining))
            if not block:
                break
            blocks.append(block)
            remaining -= len(block)
        data = b"".join(blocks)
        after = os.fstat(fd)
        current = path.lstat()
        identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        require(identity(before) == identity(after) == identity(current)
                and len(data) == before.st_size, "stable complete original bytes")
    finally:
        os.close(fd)
    item = {"path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    require(str(path) not in READS or READS[str(path)] == item, "same path retains same bytes")
    READS[str(path)] = item
    return data


def pinned(value, limit=8 * 1024 * 1024):
    require(type(value) is dict and set(value) == {"path", "bytes", "sha256"}
            and type(value["bytes"]) is int and type(value["sha256"]) is str,
            "literal path/bytes/SHA pin")
    raw = read(value["path"], limit)
    require(READS[value["path"]] == value, "pinned bytes differ: " + value["path"])
    return raw


def decode(raw):
    def pairs(values):
        result = {}
        for key, value in values:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    def bad(value):
        raise ValueError("nonfinite JSON token: " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def document(pin, limit=8 * 1024 * 1024):
    return decode(pinned(pin, limit))


def install_boundary(output):
    output = checked_path(output)
    forbidden = ("subprocess.", "socket.", "urllib.", "http.client.", "ctypes.")
    mutators = {"os.mkdir", "os.rmdir", "os.remove", "os.rename", "os.replace",
                "os.link", "os.symlink", "os.chmod", "os.chown", "os.utime", "os.truncate"}
    processes = {"os.system", "os.exec", "os.fork", "os.forkpty", "os.posix_spawn",
                 "os.spawn", "os.startfile"}
    def writable(path):
        require(not isinstance(path, int), "write by existing descriptor not admitted")
        value = checked_path(os.fsdecode(path))
        require(value == output or value.is_relative_to(output), "write outside fresh report")
    def hook(event, args):
        if event.startswith(forbidden) or event in processes:
            raise PermissionError("moment fit process capability denied: " + event)
        if event == "import" and args[0].split(".")[0] in ("numpy", "scipy", "autograd"):
            raise PermissionError("cold verification cannot import a solver package")
        if event == "open":
            path, mode, flags = args
            if not isinstance(path, int):
                require(not sealed(os.fsdecode(path)), "held-out file open denied")
            write = (isinstance(mode, str) and any(c in mode for c in "wax+"))
            write = write or bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT
                                            | os.O_TRUNC | os.O_APPEND))
            if write:
                writable(path)
        if event in mutators:
            writable(args[0])
            if event in {"os.rename", "os.replace", "os.link", "os.symlink"}:
                writable(args[1])
    sys.addaudithook(hook)


def write_new(path, value, max_bytes=8 * 1024 * 1024):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
           + "\n").encode()
    require(len(raw) <= min(max_bytes, 8 * 1024 * 1024), "bounded new numerical output")
    with pathlib.Path(path).open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    parent = os.open(pathlib.Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(parent)
    finally:
        os.close(parent)
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

