"""Bounded original files, protected descriptor cleanup and strict JSON."""
import json
import os
import stat
from hashlib import sha256
from pathlib import Path

from .q_contract import ALLOWED_FILES, CASE_IDS, MAX_FILES, TOTAL_BYTES, file_cap
from .q_failure import close_preserving

def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")

def _pairs(items):
    out = {}
    for key, value in items:
        if key in out:
            raise ValueError("duplicate JSON key")
        out[key] = value
    return out

def _no_float(value):
    raise ValueError("floating JSON number forbidden")

def _integer(value):
    if len(value) > 24:
        raise ValueError("metadata integer width")
    return int(value)

def decoded(data):
    return json.loads(data.decode("ascii"), object_pairs_hook=_pairs,
                      parse_int=_integer, parse_float=_no_float,
                      parse_constant=_no_float)

def identity(data):
    return {"bytes": len(data), "sha256": sha256(data).hexdigest()}

def read_bytes(path, cap, failure, clock):
    clock.io_check()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    first = None
    data = bytearray()
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size > cap:
            raise ValueError("bounded regular file required")
        while True:
            clock.io_check()
            chunk = os.read(fd, min(65536, cap + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
            if len(data) > cap:
                raise ValueError("read byte cap")
        after = os.fstat(fd)
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
                after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
            raise ValueError("file changed while reading")
    except BaseException as error:
        first = error, error.__traceback__
    finally:
        first = close_preserving(fd, first, failure, "read.close")
    if first is not None:
        raise first[0].with_traceback(first[1])
    clock.io_check()
    return bytes(data)

def sync_directory(path, failure):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    first = None
    try:
        os.fsync(fd)
    except BaseException as error:
        first = error, error.__traceback__
    finally:
        first = close_preserving(fd, first, failure, "directory.close")
    if first is not None:
        raise first[0].with_traceback(first[1])

class Originals:
    def __init__(self, root, failure, clock):
        self.root = Path(root)
        self.failure, self.clock = failure, clock
        self.root.mkdir(parents=True, exist_ok=False)
        (self.root / "cases").mkdir()
        (self.root / "checks").mkdir()
        for case in CASE_IDS:
            (self.root / "cases" / case).mkdir()
        sync_directory(self.root / "cases", failure)
        sync_directory(self.root, failure)
        sync_directory(self.root.parent, failure)
        self.reserved = 0
        self.sizes = {}
        self.sealed = set()

    def _put(self, name, data, append):
        self.clock.io_check()
        if name not in ALLOWED_FILES or name in self.sealed or type(data) is not bytes:
            raise ValueError("original path or immutable boundary")
        old = self.sizes.get(name, 0)
        if not append and name in self.sizes:
            raise FileExistsError(name)
        if append and not name.endswith(".jsonl"):
            raise ValueError("append requires declared event log")
        if old + len(data) > file_cap(name) or self.reserved + len(data) > TOTAL_BYTES:
            raise ValueError("original capacity exceeded")
        if name not in self.sizes and len(self.sizes) >= MAX_FILES:
            raise ValueError("original file count")
        self.sizes[name] = old + len(data)
        self.reserved += len(data)  # A failed/partial write keeps this reservation.
        path = self.root / name
        flags = os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC
        flags |= os.O_APPEND if append else os.O_EXCL
        fd = os.open(path, flags, 0o600)
        first = None
        try:
            offset = 0
            while offset < len(data):
                self.clock.io_check()
                count = os.write(fd, data[offset:offset + 65536])
                if count <= 0:
                    raise OSError("short original write")
                offset += count
            os.fsync(fd)
        except BaseException as error:
            first = error, error.__traceback__
        finally:
            first = close_preserving(fd, first, self.failure, "write.close:" + name)
            try:
                sync_directory(path.parent, self.failure)
            except BaseException as error:
                if first is None:
                    first = error, error.__traceback__
                else:
                    self.failure.secondary_only("directory.fsync:" + name, error)
        if first is not None:
            raise first[0].with_traceback(first[1])
        self.clock.io_check()

    def write(self, name, value):
        self._put(name, canonical(value), False)

    def raw(self, name, data):
        self._put(name, data, False)

    def event(self, name, value):
        self._put(name, canonical(value), True)

    def read(self, name):
        if name not in ALLOWED_FILES:
            raise ValueError("undeclared original")
        return read_bytes(self.root / name, file_cap(name), self.failure, self.clock)

    def seal(self, names):
        records = []
        for name in sorted(names):
            records.append({"path": name, **identity(self.read(name))})
        self.sealed.update(names)
        return records

    def inventory(self):
        records = []
        total = 0
        for base, directories, names in os.walk(self.root, followlinks=False):
            for directory in directories:
                if not stat.S_ISDIR(os.lstat(Path(base) / directory).st_mode):
                    raise ValueError("unexpected directory type")
            for name in names:
                relative = (Path(base) / name).relative_to(self.root).as_posix()
                if relative not in ALLOWED_FILES or len(records) >= MAX_FILES:
                    raise ValueError("undeclared retained original")
                data = self.read(relative)
                total += len(data)
                if total > TOTAL_BYTES:
                    raise ValueError("retained byte cap")
                records.append({"path": relative, **identity(data)})
        return sorted(records, key=lambda row: row["path"])
