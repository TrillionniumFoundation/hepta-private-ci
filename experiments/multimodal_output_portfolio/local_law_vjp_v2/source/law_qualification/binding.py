"""Read-only identity checks; no candidate imports."""
from pathlib import Path
import hashlib
import json
import stat


def snapshot(source_root, freeze_path, freeze_sha256):
    root = Path(source_root).resolve(strict=True)
    frozen_path = Path(freeze_path)
    if frozen_path.is_symlink() or not frozen_path.is_file():
        raise ValueError("regular source freeze required")
    frozen_before = frozen_path.stat()
    frozen = frozen_path.read_bytes()
    frozen_after = frozen_path.stat()
    fields = ("st_dev", "st_ino", "st_mode", "st_size", "st_mtime_ns", "st_ctime_ns")
    frozen_metadata = {field: getattr(frozen_before, field) for field in fields}
    if frozen_metadata != {field: getattr(frozen_after, field) for field in fields}:
        raise ValueError("source freeze metadata changed during read")
    if hashlib.sha256(frozen).hexdigest() != freeze_sha256:
        raise ValueError("source freeze identity mismatch")
    document = json.loads(frozen)
    expected = document["runtime_files"]
    paths = [item["path"] for item in expected]
    if len(paths) != len(set(paths)):
        raise ValueError("duplicate frozen path")
    actual = sorted(str(path.relative_to(root)) for path in root.rglob("*") if path.is_file())
    if actual != sorted(paths):
        raise ValueError("complete runtime source file set mismatch")
    rows = []
    for item in expected:
        relative = Path(item["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("nonlocal frozen path")
        path = root/relative
        if path.is_symlink() or not path.resolve(strict=True).is_relative_to(root):
            raise ValueError("source symlink or path escape")
        before = path.stat()
        if not stat.S_ISREG(before.st_mode):
            raise ValueError("source is not a regular file")
        data = path.read_bytes()
        after = path.stat()
        fields = ("st_dev", "st_ino", "st_mode", "st_size", "st_mtime_ns", "st_ctime_ns")
        first = {field: getattr(before, field) for field in fields}
        last = {field: getattr(after, field) for field in fields}
        digest = hashlib.sha256(data).hexdigest()
        if first != last or len(data) != item["bytes"] or digest != item["sha256"]:
            raise ValueError("source bytes or metadata changed: "+item["path"])
        rows.append({"path": item["path"], "bytes": len(data),
                     "sha256": digest, "metadata": first})
    return {"source_freeze_sha256": freeze_sha256, "source_freeze_bytes": len(frozen),
            "source_freeze_metadata": frozen_metadata,
            "files": rows}
