"""Byte-only storage for one source-frozen stateful joint update.

No model, target, optimizer, numerical audit or provider operation is implemented.
The final configuration must bind the complete namespace and finite byte caps.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import zipfile

MAX_FILE_BYTES = 4 << 20
MAX_ARTIFACT_BYTES = 96 << 20
MAX_FILES = 4096

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def json_words(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()

def unique_json(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            if k in result:
                raise ValueError("Duplicate JSON field")
            result[k] = v
        return result
    def nonfinite(token):
        raise ValueError("Nonfinite JSON token: " + token)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)

def relative(name):
    if not isinstance(name, str):
        raise TypeError("String relative filename required")
    p = Path(name)
    if (not name or p.is_absolute() or str(p) != name or ".." in p.parts
            or any(not re.fullmatch(r"[A-Za-z0-9_.-]+", x) for x in p.parts)):
        raise ValueError("Noncanonical or unsafe relative filename")
    return p

def stamp(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)

def read(path, cap=MAX_FILE_BYTES):
    path = Path(path)
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("Symlink path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        before = os.fstat(f.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not 0 <= before.st_size <= cap:
            raise ValueError("Bounded single-link regular file required")
        raw = f.read(cap+1)
        after = os.fstat(f.fileno())
    if len(raw) != before.st_size or stamp(before) != stamp(after) or stamp(after) != stamp(path.lstat()):
        raise ValueError("File changed during read")
    return raw

def create(path, raw):
    if not isinstance(raw, bytes):
        raise TypeError("Exact immutable bytes required")
    if len(raw) > MAX_FILE_BYTES:
        raise ValueError("Single file exceeds installed FSIZE limit")
    path = Path(path)
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("Symlink destination")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as f:
        if f.write(raw) != len(raw):
            raise OSError("Short original-file write")
        f.flush(); os.fsync(f.fileno())
    if read(path) != raw:
        raise ValueError("Complete written bytes differ")
    return identity(raw)

def record(path, value):
    return create(path, json_words(value))

def inventory(root, raw_cap, file_cap):
    files, total = {}, 0
    def fail(error):
        raise error
    for base, dirs, names in os.walk(root, followlinks=False, onerror=fail):
        if any((Path(base)/n).is_symlink() for n in dirs):
            raise ValueError("Output directory symlink")
        for n in sorted(names):
            p = Path(base)/n
            name = p.relative_to(root).as_posix()
            relative(name)
            raw = read(p)
            files[name] = identity(raw); total += len(raw)
            if len(files) > file_cap or total > raw_cap:
                raise ValueError("Complete output namespace exceeds declared cap")
    return files

class ByteStore:
    """Create-only raw records; every already-written prefix stays on failure."""
    def __init__(self, root, *, total_cap, file_cap, allowed_names, deadline):
        self.root = Path(root)
        if self.root.is_symlink() or not self.root.is_dir():
            raise ValueError("Existing private output directory required")
        if type(total_cap) is not int or not 0 < total_cap <= 256 << 20:
            raise ValueError("Prospective finite raw-byte bound required")
        if type(file_cap) is not int or not 0 < file_cap <= MAX_FILES:
            raise ValueError("Prospective finite file-count bound required")
        if not isinstance(allowed_names, dict) or len(allowed_names) > file_cap:
            raise ValueError("Explicit bounded scientific namespace required")
        for n, cap in allowed_names.items():
            relative(n)
            if type(cap) is not int or not 0 <= cap <= MAX_FILE_BYTES:
                raise ValueError("Per-file cap exceeds installed contract")
        self.total_cap, self.file_cap, self.allowed = total_cap, file_cap, dict(allowed_names)
        self.deadline, self.files, self.total = deadline, {}, 0

    def write(self, name, raw):
        self.deadline()
        relative(name)
        if (name not in self.allowed or name in self.files or not isinstance(raw, bytes)
                or len(raw) > self.allowed[name] or len(self.files) >= self.file_cap
                or self.total+len(raw) > self.total_cap):
            raise ValueError("Record violates frozen namespace/byte contract")
        result = create(self.root/relative(name), raw)
        self.files[name] = result
        self.total += len(raw)
        return result

    def json(self, name, value):
        return self.write(name, json_words(value))

    def verify(self, complete=False):
        current = inventory(self.root, self.total_cap, self.file_cap)
        if (current != self.files or (complete and set(current) != set(self.allowed))
                or (complete and any(n.endswith(".words") and d["bytes"]!=self.allowed[n]
                                     for n,d in current.items()))):
            raise ValueError("Complete records or prefix identity differs")
        return {"files": dict(self.files), "raw_bytes": self.total,
                "complete": set(current) == set(self.allowed)}

class PartsWriter:
    """Non-seeking ZIP sink; every actual file obeys the installed 4 MiB limit."""
    def __init__(self, paths, total_cap, deadline):
        if not paths or any(p.exists() for p in paths):
            raise ValueError("New fixed part paths required")
        if not 0 < total_cap <= min(MAX_ARTIFACT_BYTES, len(paths)*MAX_FILE_BYTES):
            raise ValueError("Prospective archive byte cap")
        self.paths, self.cap, self.deadline = tuple(paths), total_cap, deadline
        self.index, self.total, self.stream = 0, 0, None

    def tell(self):
        return self.total

    def seek(self, *_args):
        raise io.UnsupportedOperation("Streaming ZIP has no seek")

    def flush(self):
        if self.stream is not None:
            self.stream.flush(); os.fsync(self.stream.fileno())

    def close(self):
        self.flush()
        if self.stream is not None:
            self.stream.close(); self.stream = None

    def write(self, raw):
        self.deadline()
        if self.total+len(raw) > self.cap:
            raise ValueError("Complete archive exceeds prospective capacity; hold runtime")
        view = memoryview(raw)
        length = len(view)
        while view:
            if self.stream is None:
                fd = os.open(self.paths[self.index], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                self.stream = os.fdopen(fd, "wb")
            n = min(len(view), MAX_FILE_BYTES-self.total % MAX_FILE_BYTES)
            if self.stream.write(view[:n]) != n:
                raise OSError("Short streamed ZIP write")
            self.total += n; view = view[n:]
            if self.total % MAX_FILE_BYTES == 0:
                self.close(); self.index += 1
        return length

    def finish(self):
        self.close()
        for p in self.paths:
            if not p.exists():
                create(p, b"")

def archive(root, part_paths, *, raw_cap, file_cap, archive_cap, deadline):
    """Preserve all files with an exact manifest; no result-based omission."""
    root = Path(root)
    files = inventory(root, raw_cap, file_cap-1)
    if "FILE_MANIFEST.json" in files:
        raise ValueError("Reserved archive manifest already exists")
    record(root/"FILE_MANIFEST.json", {
        "schema": "stateful-joint-complete-original-files-v1", "files": files})
    files["FILE_MANIFEST.json"] = identity(read(root/"FILE_MANIFEST.json"))
    if sum(x["bytes"] for x in files.values()) > raw_cap:
        raise ValueError("Manifest makes complete raw namespace exceed bound")
    deadline()
    sink = PartsWriter(part_paths, archive_cap, deadline)
    try:
        with zipfile.ZipFile(sink, "w", zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=False) as z:
            for name in sorted(files):
                deadline()
                raw = read(root/relative(name))
                if identity(raw) != files[name]:
                    raise ValueError("Output changed before archival")
                z.writestr(name, raw)
        sink.finish()
    finally:
        sink.close()
    part_words = [read(p) for p in part_paths]
    joined = b"".join(part_words)
    with zipfile.ZipFile(io.BytesIO(joined)) as z:
        names = z.namelist()
        if len(names) != len(set(names)) or set(names) != set(files) or z.testzip() is not None:
            raise ValueError("Complete archive namespace/CRC differs")
        for name, descriptor in files.items():
            deadline()
            if identity(z.read(name)) != descriptor:
                raise ValueError("Archive member SHA differs")
    if inventory(root, raw_cap, file_cap) != files:
        raise ValueError("Raw output changed during archival")
    return {"schema":"stateful-joint-complete-archive-v1",
            "compression":"ZIP_DEFLATED level6; original member bytes unchanged",
            "archive": identity(joined), "members": len(files),
            "raw_bytes": sum(x["bytes"] for x in files.values()),
            "parts": [{"name": p.name, **identity(b)} for p, b in zip(part_paths, part_words)],
            "all_original_files_retained": True, "crc_and_each_member_sha_verified": True}
