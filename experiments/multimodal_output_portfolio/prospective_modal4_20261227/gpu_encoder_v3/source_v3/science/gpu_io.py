"""Bounded create-only IO for the independent prospective GPU encoder."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time


def need(value, code):
    if not value:
        raise ValueError(code)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def parse(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "Duplicate JSON key")
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite JSON")))


def path(root, name):
    need(type(name) is str and name and not name.startswith("/")
         and all(p not in ("", ".", "..") for p in name.split("/")), "Relative canonical name")
    value = Path(root)
    for part in name.split("/"):
        value = value / part
        need(not value.is_symlink(), "Nonsymlink task path")
    return value


def stable(file, cap):
    file = Path(file)
    need(file.is_absolute() and all(not x.is_symlink() for x in (file, *file.parents)),
         "Absolute nonsymlink input")
    with file.open("rb") as f:
        before = os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= cap, "Bounded single-link input")
        raw = f.read(cap + 1)
        after = os.fstat(f.fileno())
    token = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(token(before) == token(after) and len(raw) == before.st_size, "Stable complete input")
    return raw


def descriptor(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def checked(file, expected, cap):
    raw = stable(file, cap)
    need(descriptor(raw) == {k: expected[k] for k in ("bytes", "sha256")}, "Complete input identity")
    return raw


def sync_directory(directory):
    directory = Path(directory)
    need(directory.is_absolute() and all(not p.is_symlink() for p in (directory, *directory.parents)),
         "Absolute nonsymlink directory sync")
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        need(stat.S_ISDIR(before.st_mode), "Directory descriptor")
        os.fsync(fd)
        after = directory.lstat()
        need((before.st_dev, before.st_ino) == (after.st_dev, after.st_ino),
             "Same directory namespace after sync")
    finally:
        os.close(fd)


def ensure_directory(directory):
    directory = Path(directory)
    need(directory.is_absolute() and all(not p.is_symlink() for p in (directory, *directory.parents)),
         "Absolute nonsymlink output directory")
    missing = []
    current = directory
    while not current.exists():
        missing.append(current)
        current = current.parent
    need(current.is_dir(), "Existing directory ancestor")
    for current in reversed(missing):
        current.mkdir(mode=0o700, parents=False, exist_ok=False)
        sync_directory(current)
        sync_directory(current.parent)


def sync_directory_chain(directory):
    # Establish the newly created Store root and every ancestor entry once.
    # File writes below it subsequently sync each affected immediate parent.
    for current in (Path(directory), *Path(directory).parents):
        sync_directory(current)


def write(file, raw):
    need(type(raw) is bytes, "Original byte return")
    file = Path(file)
    need(file.is_absolute() and all(not p.is_symlink() for p in (file, *file.parents)),
         "Absolute nonsymlink output")
    ensure_directory(file.parent)
    fd = os.open(file, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            n = os.write(fd, view)
            need(type(n) is int and 0 < n <= len(view), "Progressing original write")
            view = view[n:]
        os.fsync(fd)
    finally:
        os.close(fd)
    need(stable(file, len(raw)) == raw, "Complete output readback")
    sync_directory(file.parent)
    return {"name": file.name, **descriptor(raw)}


def hash_file(file, cap, check):
    file = Path(file)
    need(all(not p.is_symlink() for p in (file, *file.parents)), "No asset symlink")
    h = hashlib.sha256()
    size = 0
    with file.open("rb") as f:
        before = os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= cap, "Exact regular asset length")
        while True:
            check()
            part = f.read(1 << 20)
            if not part:
                break
            h.update(part)
            size += len(part)
        after = os.fstat(f.fileno())
    token = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    result = {"bytes": size, "sha256": h.hexdigest()}
    need(token(before) == token(after) and size == before.st_size,
         "Whole original asset unchanged")
    return result


class Work:
    def __init__(self, seconds):
        self.start = time.monotonic()
        self.deadline = self.start + seconds

    def check(self):
        if time.monotonic() >= self.deadline:
            raise TimeoutError("Before-next-operation GPU work boundary")
