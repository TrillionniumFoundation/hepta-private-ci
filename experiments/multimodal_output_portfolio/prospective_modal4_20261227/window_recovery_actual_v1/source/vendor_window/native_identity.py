"""Read the one frozen native file with its observed, stable hard-link count.

This component is a separate recovery proposal. It does not alter the original
window producer, source manifest, generic input reader, or any system library.
"""
import hashlib
import os
from pathlib import Path
import stat


LIBC = {
    "path": "/usr/lib/x86_64-linux-gnu/libc.so.6",
    "bytes": 2125328,
    "sha256": "18840a43bdeaf17ca5ff5d8f05c1faf72eba59697d0f272594fd35aa6d3a8e8a",
}


def _token(info):
    return tuple(getattr(info, name) for name in (
        "st_dev", "st_ino", "st_mode", "st_nlink", "st_size",
        "st_mtime_ns", "st_ctime_ns",
    ))


def _read_exact(record, cap, permitted_links):
    """Open every path component without following links; read one pinned inode."""
    if type(record) is not dict or set(record) != {"path", "bytes", "sha256"}:
        raise ValueError("Exact native identity descriptor")
    path = Path(record["path"])
    if not path.is_absolute() or str(path) != record["path"] or ".." in path.parts:
        raise ValueError("Canonical absolute native identity path")
    if type(cap) is not int or type(record["bytes"]) is not int or not 0 <= record["bytes"] <= cap:
        raise ValueError("Bounded native bytes")
    directory = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    fd = None
    try:
        for part in path.parts[1:-1]:
            next_directory = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                                     dir_fd=directory)
            os.close(directory)
            directory = next_directory
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=directory)
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink not in permitted_links or before.st_size != record["bytes"]:
            raise ValueError("Declared native inode and link count")
        blocks = []
        count = 0
        digest = hashlib.sha256()
        while count < before.st_size:
            block = os.read(fd, min(1 << 20, before.st_size - count))
            if not block:
                raise OSError("Premature native-file EOF")
            count += len(block)
            digest.update(block)
            blocks.append(block)
        after = os.fstat(fd)
        by_name = os.stat(path.name, dir_fd=directory, follow_symlinks=False)
        if os.read(fd, 1) or _token(before) != _token(after) or _token(after) != _token(by_name):
            raise ValueError("Native inode or metadata changed during read")
        if count != record["bytes"] or digest.hexdigest() != record["sha256"]:
            raise ValueError("Frozen native content changed")
        return b"".join(blocks)
    finally:
        if fd is not None:
            os.close(fd)
        os.close(directory)


def read_frozen_libc(record, cap):
    if record != LIBC:
        raise ValueError("Only the separately declared frozen libc exception")
    return _read_exact(record, cap, {1, 2})


def frozen_libc_identity(path, cap):
    if str(path) != LIBC["path"]:
        raise ValueError("Only the separately declared frozen libc path")
    read_frozen_libc(LIBC, cap)
    return dict(LIBC)
