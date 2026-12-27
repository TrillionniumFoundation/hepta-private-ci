"""Flat create-only output sink with bounded original bytes and complete readback."""
import hashlib
import json
import os
from pathlib import Path
import stat

WORLD_NAMES = tuple("WORLD_%03d_TAPS.json" % i for i in range(177))
DATA_NAMES = WORLD_NAMES + ("FULL_TAP_SUMMARY.json",)
CONTROL_NAMES = ("INTENT.json", "RUNTIME_START.json", "EVENTS.jsonl", "INDEX.json",
                 "RESULT.json", "TERMINAL.json")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "bounded ordinary input")
        pieces, remaining = [], before.st_size
        while remaining:
            raw = os.read(fd, min(remaining, 65536))
            need(bool(raw), "complete bounded read")
            pieces.append(raw); remaining -= len(raw)
        need(not os.read(fd, 1), "bounded input did not grow")
        after = os.fstat(fd)
        need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "stable bounded input")
        return b"".join(pieces)
    finally:
        os.close(fd)


def check(item, cap):
    raw = read(item["path"], cap)
    need(pin(raw) == {k: item[k] for k in ("bytes", "sha256")}, "pinned original bytes")
    return raw


def encoded(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                       separators=(",", ":"))+"\n").encode("utf-8")


def write_raw(path, raw, cap):
    need(type(raw) is bytes and len(raw) <= cap, "bounded immutable output")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        offset = 0
        while offset < len(raw):
            size = os.write(fd, raw[offset:])
            need(size > 0, "complete output write")
            offset += size
        os.fsync(fd)
    finally:
        os.close(fd)
    need(read(path, cap) == raw, "complete output byte readback")
    return pin(raw)


class Sink:
    def __init__(self, root):
        self.root = Path(root)
        self.entries, self.total_bytes, self.attempted = [], 0, []

    def emit(self, name, value):
        need(type(name) is str and len(self.entries) < len(DATA_NAMES)
             and name == DATA_NAMES[len(self.entries)], "fixed output order and identity")
        need(name not in self.attempted, "no repeated output attempt")
        self.attempted.append(name)
        raw = encoded(value)
        need(len(raw) <= 4 << 20 and self.total_bytes+len(raw) <= 32 << 20,
             "finite individual and aggregate output")
        identity = write_raw(self.root/name, raw, 4 << 20)
        self.entries.append({"name": name, **identity}); self.total_bytes += len(raw)
        return identity

    def control(self, name, value):
        need(name in CONTROL_NAMES and name != "EVENTS.jsonl", "fixed control name")
        return write_raw(self.root/name, encoded(value), 1 << 20)

    def index(self):
        return {"complete": len(self.entries) == len(DATA_NAMES),
                "expected_files": len(DATA_NAMES), "complete_files": len(self.entries),
                "complete_bytes": self.total_bytes, "attempted_names": list(self.attempted),
                "entries": list(self.entries), "partial_files_preserved": True}
