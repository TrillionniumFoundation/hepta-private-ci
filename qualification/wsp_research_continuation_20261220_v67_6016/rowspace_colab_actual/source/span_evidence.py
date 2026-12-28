"""Bounded create-only originals; failed writes poison rather than retry."""
import hashlib
import json
import os
from pathlib import Path
import time

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def json_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()

class Evidence:
    def __init__(self, root, counts):
        self.root = Path(root)
        self.root.mkdir(mode=0o700, exist_ok=False)
        self.c, self.files, self.total = counts, {}, 0
        self.poison, self.events, self.closed = False, 0, False
        self.start = time.monotonic()
        self.stream = open(self.root / "EVENTS.jsonl", "xb")
    def path(self, name):
        if type(name) is not str or not name or Path(name).name != name or name in (".", ".."):
            raise ValueError("one flat evidence filename")
        return self.root / name
    def available(self, name, size):
        if self.poison or self.closed or name in self.files or len(self.files) >= 128:
            raise RuntimeError("unique open evidence writer")
        if not 0 <= size <= 4194304 or self.total + size + 262144 > 8388608:
            raise RuntimeError("4MiB individual / 8MiB total original evidence limit")
    def put(self, name, raw):
        if type(raw) is not bytes:
            raise TypeError("original bytes")
        self.available(name, len(raw))
        try:
            with open(self.path(name), "xb") as f:
                if f.write(raw) != len(raw):
                    raise OSError("short original evidence write")
                f.flush(); os.fsync(f.fileno())
        except BaseException:
            self.poison = True
            raise
        self.files[name] = pin(raw)
        self.total += len(raw)
        self.c["evidence_original_files_written"] = len(self.files)
        self.c["evidence_original_bytes_written"] = self.total
        return self.path(name)
    def json(self, name, value):
        return self.put(name, json_bytes(value))
    def adopt(self, name):
        p = self.path(name)
        if p.is_symlink() or not p.is_file():
            raise RuntimeError("ordinary completed evidence file")
        raw = p.read_bytes()
        self.available(name, len(raw))
        try:
            with open(p, "rb") as f:
                os.fsync(f.fileno())
        except BaseException:
            self.poison = True
            raise
        self.files[name] = pin(raw)
        self.total += len(raw)
        self.c["evidence_original_files_written"] = len(self.files)
        self.c["evidence_original_bytes_written"] = self.total
        return raw
    def event(self, stage, **fields):
        if self.poison or self.closed or self.events >= 128:
            raise RuntimeError("bounded event stream")
        raw = json_bytes({"sequence": self.events, "stage": stage,
                          "wall_elapsed": time.monotonic() - self.start, **fields})
        if self.stream.tell() + len(raw) > 262144:
            raise RuntimeError("256KiB event limit")
        try:
            if self.stream.write(raw) != len(raw):
                raise OSError("short event write")
            self.stream.flush(); os.fsync(self.stream.fileno())
        except BaseException:
            self.poison = True
            raise
        self.events += 1
        self.c["events_durable"] = self.events
    def finish(self):
        if self.poison or self.closed:
            raise RuntimeError("no recovery of poisoned/closed writer")
        try:
            self.stream.flush(); os.fsync(self.stream.fileno()); self.stream.close()
        except BaseException:
            self.poison = True
            raise
        self.adopt("EVENTS.jsonl")
        actual = {p.name for p in self.root.iterdir() if p.is_file() and not p.is_symlink()}
        extra, missing = sorted(actual - set(self.files)), sorted(set(self.files) - actual)
        self.json("FILE_SET_CHECK.json", {"extra": extra, "missing": missing, "passed": not extra and not missing})
        if extra or missing:
            raise RuntimeError("unindexed original evidence")
        for name, expected in self.files.items():
            if pin(self.path(name).read_bytes()) != expected:
                raise RuntimeError("original evidence changed: " + name)
        self.json("OUTPUT_INDEX.json", {"files": dict(self.files), "raw_bytes": self.total,
                                       "self_excluded": True, "events": self.events})
        self.closed = True
