"""Bounded original-byte I/O and token-preserving JSON. No numerical work on import."""
import hashlib
import json
import os
import stat
import zlib
from pathlib import Path


def need(ok, message):
    if not ok:
        raise ValueError(message)


class NumberToken(str):
    """Original JSON floating-number lexeme, never a machine float."""


def parse_unique(raw, preserve_all_number_lexemes=False):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "unique original JSON key")
            out[key] = value
        return out
    def bad(token):
        raise ValueError("nonfinite JSON constant: " + token)
    return json.loads(raw, object_pairs_hook=pairs, parse_float=NumberToken,
                      parse_int=NumberToken if preserve_all_number_lexemes else int, parse_constant=bad)


def typed_canonical(value):
    def tagged(v):
        if type(v) is dict:
            return ["object", [[k, tagged(v[k])] for k in sorted(v)]]
        if type(v) is list:
            return ["array", [tagged(x) for x in v]]
        if type(v) is NumberToken:
            return ["number_lexeme", str(v)]
        if type(v) is int:
            return ["integer", str(v)]
        if type(v) is bool:
            return ["boolean", v]
        if v is None:
            return ["null"]
        need(type(v) is str, "JSON value without machine float")
        return ["string", v]
    return encoded(tagged(value))


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def bounded_gzip(raw):
    need(type(raw) is bytes and 0 < len(raw) <= 4194304, "bounded original gzip")
    decoder = zlib.decompressobj(31)
    plain = decoder.decompress(raw, 8388609)
    need(len(plain) <= 8388608 and decoder.eof and not decoder.unconsumed_tail
         and not decoder.unused_data, "one complete gzip member under 8 MiB")
    return plain


def pin_bytes(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def checked_file(pin):
    path = Path(pin["path"])
    need(path.is_absolute() and path.resolve() == path, "absolute nonsymlink frozen path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_uid == os.getuid()
             and before.st_nlink == 1 and stat.S_IMODE(before.st_mode) == 0o600,
             "owned private single-link frozen input")
        need(before.st_size == pin["bytes"] and 0 < before.st_size <= 4194304,
             "exact bounded frozen byte length")
        chunks = []
        left = before.st_size
        while left:
            block = os.read(fd, min(left, 262144))
            need(block, "complete frozen file read")
            chunks.append(block)
            left -= len(block)
        need(not os.read(fd, 1), "frozen file has no appended suffix")
        after = os.fstat(fd)
        need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns,
              before.st_ctime_ns, before.st_mode, before.st_nlink) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns,
              after.st_ctime_ns, after.st_mode, after.st_nlink), "stable frozen file read")
    finally:
        os.close(fd)
    raw = b"".join(chunks)
    need(hashlib.sha256(raw).hexdigest() == pin["sha256"], "complete frozen SHA256")
    return raw


class Evidence:
    """Each name create-only; any partial write permanently poisons that stream."""
    def __init__(self, root, limits, total_cap, ordinary_reserve):
        self.root = Path(root)
        need(self.root.is_dir() and self.root.resolve() == self.root
             and not any(self.root.iterdir()), "new empty scientific output directory")
        self.limits = dict(limits)
        self.total_cap = total_cap
        self.ordinary_cap = total_cap - ordinary_reserve
        self.total_written = 0
        self.streams = {}
        self.poisoned = {}
        self.complete = {}
        self.actual = {}

    def _path(self, name):
        need(name in self.limits and "/" not in name and name not in (".", ".."),
             "fixed output basename")
        return self.root / name

    def _open(self, name):
        need(name not in self.complete and name not in self.poisoned,
             "no overwrite or retry of finished or poisoned output")
        if name not in self.streams:
            fd = os.open(self._path(name), os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                         os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
            self.streams[name] = fd
            self.actual[name] = 0
        return self.streams[name]

    def append(self, name, raw, terminal=False):
        need(type(raw) is bytes and len(raw) > 0, "nonempty exact output bytes")
        limit = self.total_cap if terminal else self.ordinary_cap
        need(self.actual.get(name, 0) + len(raw) <= self.limits[name], "per-file output cap")
        need(self.total_written + len(raw) <= limit, "complete output cap with terminal reserve")
        fd = self._open(name)
        try:
            offset = 0
            while offset < len(raw):
                written = os.write(fd, raw[offset:])
                need(written > 0, "positive evidence write")
                offset += written
                self.actual[name] += written
                self.total_written += written
            os.fsync(fd)
        except BaseException as exc:
            self.poisoned[name] = type(exc).__name__ + ": " + str(exc)[:512]
            os.close(self.streams.pop(name))
            raise

    def seal(self, name):
        need(name not in self.poisoned and name in self.streams, "only complete stream can seal")
        fd = self.streams.pop(name)
        try:
            os.fsync(fd)
        except BaseException as exc:
            self.poisoned[name] = type(exc).__name__ + ": " + str(exc)[:512]
            raise
        finally:
            os.close(fd)
        raw = self._path(name).read_bytes()
        need(len(raw) == self.actual[name], "whole completed output readback")
        self.complete[name] = pin_bytes(raw)
        return self.complete[name]

    def put(self, name, raw, terminal=False):
        need(name not in self.streams, "single put is create-only")
        self.append(name, raw, terminal)
        return self.seal(name)

    def json(self, name, value, terminal=False):
        return self.put(name, encoded(value), terminal)

    def event(self, value):
        raw = encoded(value)
        need(len(raw) <= 16384, "one bounded durable event")
        self.append("EVENTS.jsonl", raw)

    def close_prefixes(self):
        for name in list(self.streams):
            try:
                self.seal(name)
            except BaseException as exc:
                self.poisoned.setdefault(name, type(exc).__name__ + ": " + str(exc)[:512])

    def manifest(self):
        return {"complete_files": [{"path": n, **p} for n, p in sorted(self.complete.items())],
                "actual_written_bytes": self.total_written,
                "poisoned_streams": dict(self.poisoned),
                "prefix_file_lengths": dict(self.actual),
                "complete_file_does_not_imply_complete_state_axis": True,
                "unfinished_or_poisoned_prefix_is_not_a_complete_result": True,
                "manifest_self_excluded": True}
