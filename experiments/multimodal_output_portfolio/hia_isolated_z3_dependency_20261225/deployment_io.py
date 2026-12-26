"""Create-only retention for the isolated dependency deployment."""
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import zipfile

RAW_LIMIT = 384 << 20
ARCHIVE_LIMIT = 385 << 20

def digest_file(path):
    h = sha256()
    total = 0
    with Path(path).open("rb") as stream:
        while block := stream.read(1 << 20):
            total += len(block)
            h.update(block)
    return {"bytes": total, "sha256": h.hexdigest()}

def write_bytes(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        position = 0
        while position < len(data):
            count = os.write(fd, memoryview(data)[position:])
            if not 0 < count <= len(data) - position:
                raise OSError("write made no valid progress")
            position += count
        os.fsync(fd)
    finally:
        os.close(fd)
    result = digest_file(path)
    if result != {"bytes": len(data), "sha256": sha256(data).hexdigest()}:
        raise OSError("retained bytes differ")
    return result

def write_json(path, value):
    return write_bytes(path, (json.dumps(value, sort_keys=True, indent=2) + "\n").encode())

def snapshot(root):
    root = Path(root)
    files, links, total = {}, {}, 0
    for directory, names, basenames in os.walk(root, followlinks=False):
        for name in list(names) + basenames:
            path = Path(directory) / name
            relative = str(path.relative_to(root))
            mode = path.lstat().st_mode
            if stat.S_ISLNK(mode):
                target = os.readlink(path)
                if not path.resolve(strict=False).is_relative_to(root.resolve()):
                    raise ValueError("retained symlink leaves the new deployment")
                raw = target.encode()
                links[relative] = {"target": target, "bytes": len(raw),
                                   "sha256": sha256(raw).hexdigest()}
                total += len(raw)
            elif stat.S_ISREG(mode):
                files[relative] = digest_file(path)
                total += files[relative]["bytes"]
            elif not stat.S_ISDIR(mode):
                raise ValueError("special file in deployment originals")
            if total > RAW_LIMIT:
                raise ValueError("deployment originals exceed the fixed archive admission")
    return {"files": files, "symlinks": links, "total_bytes": total}

def archive(root, destination):
    root = Path(root)
    inventory = snapshot(root)
    with zipfile.ZipFile(destination, "x", compression=zipfile.ZIP_STORED) as output:
        for name in sorted(inventory["files"]):
            output.write(root / name, name)
        for name, row in sorted(inventory["symlinks"].items()):
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            output.writestr(info, row["target"].encode())
    with Path(destination).open("r+b") as stream:
        os.fsync(stream.fileno())
    if Path(destination).stat().st_size > ARCHIVE_LIMIT:
        raise ValueError("complete archive exceeds fixed transport admission")
    with zipfile.ZipFile(destination) as source:
        expected = {**inventory["files"], **inventory["symlinks"]}
        if len(source.infolist()) != len(expected) or set(source.namelist()) != set(expected):
            raise ValueError("archive inventory differs")
        for name, row in expected.items():
            h = sha256()
            size = 0
            with source.open(name) as stream:
                while block := stream.read(1 << 20):
                    h.update(block)
                    size += len(block)
            if {"bytes": size, "sha256": h.hexdigest()} != {"bytes": row["bytes"], "sha256": row["sha256"]}:
                raise ValueError("archive member differs")
    return {**digest_file(destination), "path": str(destination),
            "members": len(inventory["files"]) + len(inventory["symlinks"]),
            "complete": True}
