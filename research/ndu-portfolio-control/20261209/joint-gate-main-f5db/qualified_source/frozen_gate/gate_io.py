"""Small durable receipts for the explicit actual-neural joint gate."""

import hashlib
import json
import os
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(part)
    return value.hexdigest()


def write(path, value):
    path = Path(path)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    descriptor = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def inventory(directory):
    directory = Path(directory)
    files = {}
    for path in sorted(directory.rglob("*")):
        require(not path.is_symlink() and (path.is_file() or path.is_dir()), "Aliased evidence object")
        if path.is_file() and path.name != "ALL_FILES.json":
            files[path.relative_to(directory).as_posix()] = {"bytes": path.stat().st_size, "sha256": sha(path)}
    result = {"files": files, "file_count": len(files), "bytes": sum(v["bytes"] for v in files.values())}
    write(directory / "ALL_FILES.json", result)
    return result
