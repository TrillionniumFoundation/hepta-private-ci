"""Create-only originals and bounded inventories for a new Git acquisition."""
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import zipfile

DIRECTORY_LIMIT = 512 << 20
ARCHIVE_LIMIT = 514 << 20
ENTRY_LIMIT = 32768

def digest_file(path):
    result, count = sha256(), 0
    with Path(path).open("rb") as stream:
        while block := stream.read(1 << 20):
            result.update(block)
            count += len(block)
    return {"bytes": count, "sha256": result.hexdigest()}

def write_bytes(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        offset = 0
        while offset < len(data):
            count = os.write(fd, memoryview(data)[offset:])
            if not 0 < count <= len(data) - offset:
                raise OSError("retention write made no valid progress")
            offset += count
        os.fsync(fd)
    finally:
        os.close(fd)
    wanted = {"bytes": len(data), "sha256": sha256(data).hexdigest()}
    if digest_file(path) != wanted:
        raise OSError("retained bytes differ")
    return wanted

def write_json(path, value):
    return write_bytes(path, (json.dumps(value, sort_keys=True, indent=2) + "\n").encode())

def inventory(roots, *, hashes=False, stable=False):
    files, total, entries, vanished = {}, 0, 0, 0
    for prefix, root in roots.items():
        root = Path(root)
        if not root.exists():
            continue
        def onerror(exc):
            raise exc
        for directory, dirs, names in os.walk(root, followlinks=False, onerror=onerror):
            for name in dirs + names:
                path = Path(directory) / name
                entries += 1
                if entries > ENTRY_LIMIT:
                    raise ValueError("new directory entry admission exceeded")
                try:
                    status = path.lstat()
                except FileNotFoundError:
                    if stable:
                        raise
                    vanished += 1
                    continue
                if stat.S_ISLNK(status.st_mode):
                    raise ValueError("symlink in new acquisition")
                if stat.S_ISDIR(status.st_mode):
                    continue
                if not stat.S_ISREG(status.st_mode) or status.st_nlink != 1:
                    raise ValueError("nonprivate regular file in new acquisition")
                relative = prefix + "/" + path.relative_to(root).as_posix()
                total += status.st_size
                if total > DIRECTORY_LIMIT:
                    raise ValueError("new repository plus evidence exceeds 512 MiB")
                if hashes:
                    row = digest_file(path)
                    after = path.stat()
                    if (row["bytes"] != status.st_size or
                            (status.st_dev, status.st_ino, status.st_size, status.st_mtime_ns) !=
                            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)):
                        raise ValueError("acquisition file changed during inventory")
                    files[relative] = row
    return {"files": files, "total_bytes": total, "entries": entries,
            "vanished_during_live_scan": vanished}

def archive(roots, destination):
    before = inventory(roots, hashes=True, stable=True)
    with zipfile.ZipFile(destination, "x", compression=zipfile.ZIP_STORED) as output:
        for name in sorted(before["files"]):
            prefix, relative = name.split("/", 1)
            output.write(Path(roots[prefix]) / relative, name)
    with Path(destination).open("r+b") as stream:
        os.fsync(stream.fileno())
    if Path(destination).stat().st_size > ARCHIVE_LIMIT:
        raise ValueError("full original ZIP exceeds 514 MiB admission")
    with zipfile.ZipFile(destination) as source:
        if len(source.infolist()) != len(before["files"]) or set(source.namelist()) != set(before["files"]):
            raise ValueError("full archive inventory differs")
        for name, expected in before["files"].items():
            result, count = sha256(), 0
            with source.open(name) as stream:
                while block := stream.read(1 << 20):
                    result.update(block)
                    count += len(block)
            if {"bytes": count, "sha256": result.hexdigest()} != expected:
                raise ValueError("archived member bytes differ")
    return {"path": str(destination), **digest_file(destination),
            "members": len(before["files"]), "complete": True}
