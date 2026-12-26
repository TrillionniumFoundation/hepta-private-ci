"""Standard-library complete writes and immutable file identity helpers."""
import hashlib
import json
import os
from pathlib import Path

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def file_sha(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while chunk := stream.read(1 << 20):
            result.update(chunk)
    return result.hexdigest()

def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode()

def write(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb", buffering=0) as stream:
        view = memoryview(raw)
        while view:
            count = stream.write(view)
            if not count:
                raise OSError("Non-progressing complete write")
            view = view[count:]
        os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise OSError("Readback differs: " + str(path))

def copy_file(source, destination, expected):
    source, destination = Path(source), Path(destination)
    if source.is_symlink():
        raise ValueError("Symlink in immutable input")
    destination.parent.mkdir(parents=True, exist_ok=True)
    result, size = hashlib.sha256(), 0
    with source.open("rb") as inp, destination.open("xb", buffering=0) as out:
        while chunk := inp.read(1 << 20):
            result.update(chunk)
            size += len(chunk)
            if size > expected["bytes"]:
                raise ValueError("Source grew during copy")
            view = memoryview(chunk)
            while view:
                count = out.write(view)
                if not count:
                    raise OSError("Non-progressing source copy")
                view = view[count:]
        os.fsync(out.fileno())
    if (size != expected["bytes"] or result.hexdigest() != expected["sha256"]
            or file_sha(destination) != expected["sha256"]):
        raise ValueError("Immutable source copy differs")

def safe_path(root, name):
    relative = Path(name)
    if (type(name) is not str or not name or relative.is_absolute()
            or ".." in relative.parts or relative.as_posix() != name):
        raise ValueError("Unsafe relative member")
    path = root / relative
    if path.is_symlink() or not path.resolve(strict=True).is_relative_to(root.resolve(strict=True)):
        raise ValueError("Unsafe member resolution")
    return path

def check_members(root, members):
    for name, item in members.items():
        path = safe_path(root, name)
        if (type(item["bytes"]) is not int or item["bytes"] < 0
                or path.stat().st_size != item["bytes"] or file_sha(path) != item["sha256"]):
            raise ValueError("Immutable member differs: " + name)

def manifest(root):
    result = {}
    for path in sorted(Path(root).rglob("*")):
        if path.is_symlink():
            raise ValueError("Symlink in original output")
        if path.is_file():
            result[path.relative_to(root).as_posix()] = {
                "bytes": path.stat().st_size, "sha256": file_sha(path)}
    return result
