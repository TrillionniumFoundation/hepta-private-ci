"""Small stdlib-only first gate; no local helper is loaded before its frozen bytes."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys


def need(ok, name):
    if not ok:
        raise ValueError(name)


def identity(path):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical_file:" + str(path))
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "single_link_file:" + str(path))
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    after = path.lstat()
    need(all(getattr(before, k) == getattr(after, k) for k in
             ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")), "stable_file")
    return dict(bytes=after.st_size, sha256=h.hexdigest())


def inventory(root):
    need(root.is_absolute() and root.resolve(strict=True) == root, "canonical_tree")
    rows = {}
    for path in sorted(root.rglob("*")):
        need(not path.is_symlink() and (path.is_file() or path.is_dir()), "ordinary_closed_tree")
        if path.is_file():
            rows[str(path.relative_to(root))] = identity(path)
    return rows

