"""Bounded source identity admission; no candidate imports or execution."""
import hashlib
import json
from pathlib import Path
import stat


def sha(path):
    path = Path(path)
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > 8 * 1024 * 1024:
        raise ValueError("bounded single-link regular original required")
    value = hashlib.sha256(path.read_bytes()).hexdigest()
    after = path.lstat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
        after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns
    ):
        raise ValueError("source changed during read")
    return value


def source_guard(manifest_path, expected_sha256):
    manifest_path = Path(manifest_path)
    if sha(manifest_path) != expected_sha256:
        raise ValueError("source manifest differs")
    manifest = json.loads(manifest_path.read_bytes())
    if manifest["schema"] != "hepta.mem.direct-quarter.source-manifest.v1":
        raise ValueError("source schema")
    selected = {}
    for item in manifest["source_files"]:
        relative = Path(item["path"])
        if relative.is_absolute() or ".." in relative.parts or str(relative) in selected:
            raise ValueError("source path/duplicate")
        path = manifest_path.parent / relative
        if path.stat().st_size != item["bytes"] or sha(path) != item["sha256"]:
            raise ValueError("source identity: " + str(relative))
        selected[str(relative)] = {"bytes": item["bytes"], "sha256": item["sha256"]}
    if not 1 <= len(selected) <= 64:
        raise ValueError("bounded source closure")
    return selected
