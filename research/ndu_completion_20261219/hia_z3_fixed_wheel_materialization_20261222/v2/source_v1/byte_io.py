"""Bounded byte primitives for one fixed Z3 wheel materialization."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time

ROOT = Path("/home/qian-qi/.cache/ndu-hia-z3-fixed-wheel-materialization-282018167c22-v2")
CHUNK = 1024 * 1024


def require(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def guard(deadline):
    require(time.monotonic() < deadline, "deadline")


def identity(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_uid,
            st.st_gid, st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def file_pin(path, cap, deadline):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path, "canonical_file")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "regular_single_link")
    require(before.st_size <= cap, "file_cap")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    digest, size = hashlib.sha256(), 0
    try:
        require(identity(os.fstat(fd)) == identity(before), "file_open_identity")
        while True:
            guard(deadline)
            block = os.read(fd, CHUNK)
            guard(deadline)
            if not block:
                break
            size += len(block)
            require(size <= cap, "file_read_cap")
            digest.update(block)
        require(identity(os.fstat(fd)) == identity(before), "file_fd_unchanged")
    finally:
        os.close(fd)
    require(identity(path.lstat()) == identity(before), "file_path_unchanged")
    require(size == before.st_size, "file_size")
    guard(deadline)
    return {"bytes": size, "sha256": digest.hexdigest()}


def read_pinned(path, pin, cap, deadline):
    require(file_pin(path, cap, deadline) == pin, "input_pin")
    with open(path, "rb") as stream:
        data = stream.read(cap + 1)
    require(len(data) <= cap and len(data) == pin["bytes"], "input_read_size")
    require(hashlib.sha256(data).hexdigest() == pin["sha256"], "input_read_sha")
    guard(deadline)
    return data


def write_new(path, data, deadline):
    guard(deadline)
    path = Path(path)
    require(path.parent.resolve(strict=True) == path.parent, "write_parent_canonical")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    guard(deadline)
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def write_json(path, value, deadline):
    data = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    require(len(data) <= 1024 * 1024, "json_output_cap")
    return write_new(path, data, deadline)


def mkdir_new(path):
    path = Path(path)
    require(path.parent.resolve(strict=True) == path.parent, "mkdir_parent_canonical")
    path.mkdir(mode=0o700, exist_ok=False)
    require(path.resolve(strict=True) == path and path.stat().st_uid == os.getuid(), "owned_directory")

