"""Independent full400 byte-aware packs; original v3 files are unchanged."""
import hashlib
import json
import os
from pathlib import Path
import re
import struct

MAGIC = b"HN4PK01\n"
HEADER = struct.Struct("<BQ32s")
KINDS = {"npy": 1, "node": 2, "graph": 3, "bytes": 4}
NAMES = {value: key for key, value in KINDS.items()}
MAX_PACK = (64 << 20) - 1
MAX_RECORDS = 250000
NAME = re.compile(r"[A-Za-z0-9_]+\Z")

def compact(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")

def content_key(kind, raw):
    if kind not in KINDS or type(raw) is not bytes:
        raise TypeError("Typed immutable record bytes required")
    return kind + ":" + hashlib.sha256(raw).hexdigest()

def admit_name(name):
    if type(name) is not str or NAME.fullmatch(name) is None:
        raise ValueError("One safe capture name is required")
    return name

class PackWriter:
    def __init__(self, path):
        self.path = Path(path)
        self.fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        self.raw = bytearray(MAGIC)
        self.written = 0
        self.records = 0
        self.failed = False
        self.closed = False
        self._write = os.write

    def _flush(self, final=False):
        while self.written < len(self.raw) and (final or len(self.raw) - self.written >= 65536):
            stop = min(len(self.raw), self.written + 65536)
            view = memoryview(self.raw)[self.written:stop]
            try:
                count = self._write(self.fd, view)
            except BaseException:
                self.failed = True
                raise
            finally:
                view.release()
            if type(count) is not int or count <= 0 or count > stop - self.written:
                self.failed = True
                raise OSError("Non-progressing or invalid pack write")
            self.written += count

    def append(self, kind, raw):
        if self.closed or self.failed:
            raise RuntimeError("A failed or closed pack cannot receive records")
        key = content_key(kind, raw)
        if self.records >= MAX_RECORDS or len(self.raw) + HEADER.size + len(raw) > MAX_PACK:
            raise ValueError("Fixed pack record/byte bound exceeded")
        self.raw.extend(HEADER.pack(KINDS[kind], len(raw), bytes.fromhex(key.split(":")[1])))
        self.raw.extend(raw)
        self.records += 1
        self._flush()
        return key

    def finish(self):
        if self.closed:
            raise RuntimeError("Pack finalization is single-use")
        errors = []
        try:
            if not self.failed:
                self._flush(final=True)
        except BaseException as error:
            errors.append(repr(error))
        try:
            os.fsync(self.fd)
        except BaseException as error:
            errors.append(repr(error))
        try:
            os.close(self.fd)
        except BaseException as error:
            errors.append(repr(error))
        self.closed = True
        try:
            actual = self.path.read_bytes()
            if actual != self.raw[:self.written]:
                raise OSError("Exact pack prefix readback differs")
        except BaseException as error:
            errors.append(repr(error))
        if self.failed or self.written != len(self.raw) or errors:
            raise OSError("Pack finalization failed: " + repr(errors))
        return {"bytes": self.written, "sha256": hashlib.sha256(self.raw).hexdigest(),
                "records": self.records}

def scan_pack(path, expected):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Pack must be a retained regular file")
    if (type(expected.get("records")) is not int or not 0 <= expected["records"] <= MAX_RECORDS
            or type(expected.get("bytes")) is not int or not len(MAGIC) <= expected["bytes"] <= MAX_PACK
            or path.stat().st_size != expected["bytes"]):
        raise ValueError("Pack length differs")
    with path.open("rb") as stream:
        raw = stream.read(MAX_PACK + 1)
    if len(raw) != expected["bytes"]:
        raise ValueError("Pack changed during bounded read")
    if hashlib.sha256(raw).hexdigest() != expected["sha256"] or not raw.startswith(MAGIC):
        raise ValueError("Pack identity or magic differs")
    result, offset = {}, len(MAGIC)
    while offset < len(raw):
        if len(result) >= MAX_RECORDS or len(raw) - offset < HEADER.size:
            raise ValueError("Incomplete or overfull record header")
        code, size, digest = HEADER.unpack_from(raw, offset)
        offset += HEADER.size
        if code not in NAMES or size > len(raw) - offset:
            raise ValueError("Unknown or truncated content record")
        value = raw[offset:offset + size]
        kind = NAMES[code]
        key = content_key(kind, value)
        if key.split(":")[1] != digest.hex() or key in result:
            raise ValueError("Record hash differs or duplicate new content")
        result[key] = {"path": path, "offset": offset, "bytes": size}
        offset += size
    if len(result) != expected["records"]:
        raise ValueError("Record count differs")
    return result

def read_record(locator, key):
    with locator["path"].open("rb") as stream:
        stream.seek(locator["offset"])
        raw = stream.read(locator["bytes"])
    if len(raw) != locator["bytes"] or content_key(key.split(":")[0], raw) != key:
        raise ValueError("Referenced record changed")
    return raw
