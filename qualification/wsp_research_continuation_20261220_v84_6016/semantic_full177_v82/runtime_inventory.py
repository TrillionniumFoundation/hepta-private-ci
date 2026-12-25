"""Read-only local runtime identity; no model or input-table operations."""
import hashlib
import os
from pathlib import Path
import stat
import sys

LIMIT_FILE = 32 << 20
LIMIT_TOTAL = 128 << 20


def need(ok, message):
    if not ok:
        raise ValueError(message)


def file_identity(path):
    path = str(Path(path).resolve(strict=True))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= LIMIT_FILE,
             "bounded ordinary runtime file")
        digest, total = hashlib.sha256(), 0
        while total < before.st_size:
            raw = os.read(fd, min(65536, before.st_size-total))
            need(bool(raw), "complete runtime read")
            digest.update(raw); total += len(raw)
        need(not os.read(fd, 1), "runtime file did not grow")
        after = os.fstat(fd)
        need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns),
             "stable runtime file")
        return {"path": path, "bytes": total, "sha256": digest.hexdigest()}
    finally:
        os.close(fd)


def inventory(excluded_source_roots):
    """Record actual modules, existing caches and mapped-file bytes, without imports."""
    roots = tuple(str(Path(p).resolve(strict=True))+os.sep for p in excluded_source_roots)
    files, module_origins = set(), {}
    for name, module in tuple(sys.modules.items()):
        path = getattr(module, "__file__", None)
        if name == "__main__" or not path or path.startswith("<"):
            continue
        path = str(Path(path).resolve(strict=True))
        if any(path.startswith(root) for root in roots):
            continue
        files.add(path); module_origins[name] = path
        cached = getattr(module, "__cached__", None)
        if cached and Path(cached).is_file():
            files.add(str(Path(cached).resolve(strict=True)))
    executable = str(Path(sys.executable).resolve(strict=True))
    files.add(executable)
    fd = os.open("/proc/self/maps", os.O_RDONLY)
    try:
        parts, size = [], 0
        while True:
            part = os.read(fd, min(65536, (1 << 20)+1-size))
            if not part:
                break
            parts.append(part); size += len(part)
            need(size <= 1 << 20, "bounded complete process maps")
        raw = b"".join(parts)
    finally:
        os.close(fd)
    mapped = set()
    for line in raw.decode("utf-8", "strict").splitlines():
        parts = line.split(None, 5)
        if len(parts) != 6 or not parts[5].startswith("/"):
            continue
        need(not parts[5].endswith(" (deleted)"), "mapped image not deleted")
        path = str(Path(parts[5]).resolve(strict=True))
        info = os.stat(path, follow_symlinks=False)
        major, minor = (int(v, 16) for v in parts[3].split(":"))
        need(stat.S_ISREG(info.st_mode) and info.st_size > 0
             and info.st_ino == int(parts[4])
             and os.major(info.st_dev) == major and os.minor(info.st_dev) == minor,
             "actual mapped image inode and device")
        mapped.add(path); files.add(path)
    need(len(files) <= 256, "finite runtime file count")
    records, total = [], 0
    for path in sorted(files):
        item = file_identity(path); total += item["bytes"]
        need(total <= LIMIT_TOTAL, "finite runtime aggregate bytes")
        records.append(item)
    return {"schema": "q147-v82-local-runtime-files-v1", "python_version": sys.version,
            "executable": executable, "files": records, "total_bytes": total,
            "module_origins": dict(sorted(module_origins.items())), "mapped_paths": sorted(mapped),
            "actual_mapped_inode_device_checked": True, "numpy_loaded": "numpy" in sys.modules}


def verify(expected, excluded_source_roots):
    actual = inventory(excluded_source_roots)
    need(expected["schema"] == actual["schema"] and not actual["numpy_loaded"]
         and expected["python_version"] == actual["python_version"]
         and expected["executable"] == actual["executable"], "actual pinned Python runtime")
    frozen = {item["path"]: item for item in expected["files"]}
    need(len(frozen) == len(expected["files"])
         and all(frozen.get(item["path"]) == item for item in actual["files"]),
         "all actual runtime files source-bound")
    need(all(expected["module_origins"].get(name) == path
             for name, path in actual["module_origins"].items())
         and set(actual["mapped_paths"]) <= set(expected["mapped_paths"]),
         "actual module and image closure")
    return actual
