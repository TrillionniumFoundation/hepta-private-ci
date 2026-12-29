"""Bounded regular-file I/O for the controlled research caller."""
import os
from pathlib import Path
import stat

from .records import encoded, require

MAX_CONTROL = 1_048_576
MAX_BINARY = 16_777_216


def stamp(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns)


def read_bounded(path, limit):
    path = Path(path)
    require(path.is_absolute() and len(os.fsencode(path)) <= 4096, "bounded_absolute_path")
    require(type(limit) is int and 0 <= limit <= MAX_BINARY, "file_read_limit")
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
    descriptor = os.open(path, flags)
    try:
        before = os.fstat(descriptor)
        named = path.stat(follow_symlinks=False)
        require(stat.S_ISREG(before.st_mode) and stamp(before) == stamp(named)
                and before.st_size <= limit, "regular_file_identity_or_size")
        chunks, size = [], 0
        while size <= limit:
            raw = os.read(descriptor, min(65536, limit+1-size))
            if not raw:
                break
            chunks.append(raw)
            size += len(raw)
        after, named = os.fstat(descriptor), path.stat(follow_symlinks=False)
        require(size == before.st_size and size <= limit
                and stamp(before) == stamp(after) == stamp(named), "file_changed_or_grew")
        return b"".join(chunks)
    finally:
        os.close(descriptor)


def sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write_new(path, raw, limit=MAX_CONTROL):
    path = Path(path)
    require(type(raw) is bytes and len(raw) <= limit, "publication_bytes")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
    with os.fdopen(descriptor, "wb") as handle:
        require(handle.write(raw) == len(raw), "publication_short_write")
        handle.flush()
        os.fsync(handle.fileno())
    sync_directory(path.parent)


def publish_json(path, value):
    path = Path(path)
    pending = path.with_name("."+path.name+".pending")
    write_new(pending, encoded(value)+b"\n")
    os.link(pending, path, follow_symlinks=False)
    sync_directory(path.parent)
    pending.unlink()
    sync_directory(path.parent)
