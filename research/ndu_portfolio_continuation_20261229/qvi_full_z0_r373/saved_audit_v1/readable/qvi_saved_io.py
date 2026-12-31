"""Bounded read-only evidence I/O; first errors and independent cleanup retained."""
import hashlib
import io
import json
import math
import os
from pathlib import Path
import stat
import time
import zipfile

MIB = 1 << 20


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate JSON object key")
        result[key] = value
    return result


def decode(raw):
    def bad_constant(value):
        raise ValueError("nonfinite JSON constant")
    def finite_float(text):
        value = float(text)
        need(math.isfinite(value), "nonfinite JSON number")
        return value
    return json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=bad_constant,
                      parse_float=finite_float)


def meta(st):
    return [getattr(st, key) for key in ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid",
            "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")]


class Errors:
    def __init__(self):
        self.primary, self.later, self.cleanup, self.objects = None, [], [], []

    def record(self, stage, error, cleanup=False):
        self.objects.append(error)
        row = {"stage": stage, "type": type(error).__name__, "message": None}
        try:
            row["message"] = str(error)[:2048]
        except BaseException as formatting:
            self.objects.append(formatting)
            row["formatting_error_type"] = type(formatting).__name__
        if cleanup:
            self.cleanup.append(row)
        elif self.primary is None:
            self.primary = row
        else:
            self.later.append(row)

    def safe(self, stage, function):
        try:
            return function()
        except BaseException as error:
            self.record(stage, error, cleanup=True)
            return None

    def snapshot(self):
        return {"primary": self.primary, "later": self.later[:], "cleanup": self.cleanup[:]}

    def ok(self):
        return self.primary is None and not self.later and not self.cleanup


class Work:
    def __init__(self, errors):
        self.errors = errors
        self.deadline = time.monotonic() + 90
        self.read_bytes, self.write_bytes = 0, 0
        self.reads, self.writes = [], []

    def clock(self):
        need(time.monotonic() < self.deadline, "saved-audit common deadline")

    def read(self, path, cap, stage):
        self.clock()
        path = Path(path)
        row = {"stage": stage, "path": str(path), "before": None, "after": None, "pin": None}
        self.reads.append(row)
        fd = None
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            before = os.fstat(fd)
            row["before"] = meta(before)
            need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "regular bounded original")
            pieces, count = [], 0
            while True:
                self.clock()
                piece = os.read(fd, min(65536, cap + 1 - count))
                if not piece:
                    break
                count += len(piece)
                self.read_bytes += len(piece)
                need(count <= cap and self.read_bytes <= 128 * MIB, "audit read cap")
                pieces.append(piece)
            raw = b"".join(pieces)
            row["pin"] = pin(raw)
            row["after"] = meta(os.fstat(fd))
            row["path_after"] = meta(os.lstat(path))
            need(row["before"] == row["after"] == row["path_after"], "same-fd/path identity changed")
            return raw, row
        finally:
            if fd is not None:
                self.errors.safe(stage + ":close", lambda: os.close(fd))

    def write(self, path, raw, final=False):
        self.clock()
        need(len(raw) <= 4 * MIB, "audit single-file cap")
        limit = 8 * MIB if final else 7 * MIB
        need(self.write_bytes + len(raw) <= limit, "audit output/final reserve")
        row = {"path": str(path), "wanted": pin(raw), "committed": False}
        self.writes.append(row)
        fd = None
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            position = 0
            while position < len(raw):
                self.clock()
                count = os.write(fd, raw[position:])
                need(0 < count <= len(raw) - position, "audit short write")
                position += count
                self.write_bytes += count
            os.fsync(fd)
            row["committed"] = True
        finally:
            if fd is not None:
                self.errors.safe("audit_write_close", lambda: os.close(fd))
        actual, _ = self.read(path, 4 * MIB, "audit_output_readback")
        need(actual == raw, "audit output full readback")
        return pin(raw)


def basename(name):
    need(type(name) is str and name not in ("", ".", "..") and "/" not in name
         and "\\" not in name and "\x00" not in name and len(name.encode("utf-8")) <= 160,
         "fixed basename")
    return name


def zip_members(raw, expected_names, work, errors, stored=True, ordered=True):
    """Read members in memory, never extract or execute their bytes."""
    need(len(raw) <= 28 * MIB and len(expected_names) <= 64, "bounded ZIP and member set")
    buffer, archive, bodies = io.BytesIO(raw), None, {}
    try:
        archive = zipfile.ZipFile(buffer, "r")
        infos = archive.infolist()
        observed = [item.filename for item in infos]
        need(len(observed) == len(expected_names) and len(set(observed)) == len(observed),
             "unique exact ZIP member count")
        need(observed == list(expected_names) if ordered else set(observed) == set(expected_names),
             "exact ZIP member names/order")
        total = 0
        for item in infos:
            work.clock()
            name = item.filename
            need(not name.startswith("/") and "\\" not in name and "\x00" not in name
                 and all(part not in ("", ".", "..") for part in name.split("/")),
                 "safe fixed ZIP member name")
            need(not item.is_dir() and not stat.S_ISLNK(item.external_attr >> 16)
                 and not item.flag_bits & 1 and item.file_size <= 4 * MIB,
                 "ZIP original file metadata")
            if stored:
                need(item.compress_type == zipfile.ZIP_STORED, "lossless stored archive method")
            total += item.file_size
            need(total <= 28 * MIB, "ZIP expanded bound")
            stream = None
            try:
                stream = archive.open(item, "r")
                body = stream.read(item.file_size + 1)
                need(len(body) == item.file_size and stream.read(1) == b"", "full ZIP member/CRC")
                bodies[name] = body
            finally:
                if stream is not None:
                    errors.safe("zip_member_close:" + name, stream.close)
        return bodies
    finally:
        if archive is not None:
            errors.safe("zip_close", archive.close)
        errors.safe("zip_buffer_close", buffer.close)
