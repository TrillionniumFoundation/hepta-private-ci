"""Bind complete retained public observations without following fixture links."""
import hashlib
import os
from pathlib import Path
import stat


def capture(root):
    root = Path(root)
    records = {}
    for path in sorted(root.rglob("*")):
        before = path.lstat()
        if stat.S_ISLNK(before.st_mode):
            raw = os.fsencode(os.readlink(path))
            kind = "symlink"
        elif stat.S_ISREG(before.st_mode):
            raw = path.read_bytes()
            kind = "file"
        elif stat.S_ISDIR(before.st_mode):
            raw, kind = b"", "directory"
        else:
            raise RuntimeError("unexpected retained public observation kind: " + str(path))
        after = path.lstat()
        fields = ("st_dev", "st_ino", "st_mode", "st_size", "st_mtime_ns", "st_ctime_ns")
        if any(getattr(before, key) != getattr(after, key) for key in fields):
            raise RuntimeError("public evidence changed during capture: " + str(path))
        records[str(path.relative_to(root))] = {
            "kind": kind, "mode": stat.S_IMODE(before.st_mode), "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest()}
    return {"root": str(root), "files": records}


def recheck(receipt):
    if capture(Path(receipt["root"])) != receipt:
        raise RuntimeError("complete retained public observations changed")


def files(paths):
    result = {}
    for path in sorted(map(Path, paths)):
        if path.resolve(strict=True) != path or not stat.S_ISREG(path.lstat().st_mode):
            raise RuntimeError("retained summary must be a canonical regular file")
        raw = path.read_bytes()
        result[str(path)] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    return result


def recheck_files(receipt):
    if files(receipt) != receipt:
        raise RuntimeError("retained summary evidence changed")
