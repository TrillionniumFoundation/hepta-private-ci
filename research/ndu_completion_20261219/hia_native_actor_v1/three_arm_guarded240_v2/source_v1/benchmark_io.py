"""Create-only bounded files and full content/metadata observations."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time

ROOT = Path("/home/qian-qi/.cache/ndu-hia-actor-three-arm-240-282018-v2")
MAX_FILE = 16 << 20
WRITE_CAP = 64 << 20
READ_CAP = 512 << 20


def need(value, rule):
    if not value:
        raise ValueError(rule)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def raw_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "unique JSON keys")
        out[key] = value
    return out


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def meta(v):
    return [v.st_dev, v.st_ino, v.st_mode, v.st_uid, v.st_gid, v.st_nlink, v.st_size,
            str(v.st_mtime_ns), str(v.st_ctime_ns)]


class Budget:
    def __init__(self, start):
        self.start, self.final = start, False
        self.work, self.created, self.roots = {}, {}, {}
        self.native_fd, self.native_count, self.native_bytes = None, 0, 0
        self.native_digest = hashlib.sha256()
        self.native_journal = {"attempts":0,"records_written":0,"records_fsynced":0,
            "closed":False,"unpersisted_tail_possible_on_H_kill":True}

    def tick(self):
        need(time.monotonic() - self.start <= (110 if self.final else 90),
             "fixed shared work/final clock")

    def bump(self, key, amount, cap):
        need(type(amount) is int and amount >= 0, "nonnegative IO work")
        value = self.work.get(key, 0) + amount
        need(value <= cap, "IO cap " + key)
        self.work[key] = value

    def open(self, path, flags, mode=0o600):
        self.tick()
        self.bump("open_attempts", 1, 8192)
        fd = os.open(path, flags, mode)
        self.work["opens"] = self.work.get("opens", 0) + 1
        return fd

    def close(self, fd):
        self.work["close_attempts"] = self.work.get("close_attempts", 0) + 1
        os.close(fd)
        self.work["closes"] = self.work.get("closes", 0) + 1

    def read(self, path, cap, keep=True):
        self.tick()
        path = Path(path)
        need(path.is_absolute() and path.resolve(strict=True) == path,
             "canonical explicit read path")
        fd = self.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            before = os.fstat(fd)
            need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap,
                 "bounded regular input")
            chunks, digest, size = [], hashlib.sha256(), 0
            while True:
                self.tick()
                count = min(65536, cap - size + 1)
                need(count > 0, "EOF sentinel")
                self.bump("read_attempts", 1, 16384)
                self.bump("read_requested_bytes", count, READ_CAP)
                part = os.read(fd, count)
                self.bump("read_returned_bytes", len(part), READ_CAP)
                size += len(part)
                need(size <= cap, "full-file read bound")
                if not part:
                    break
                digest.update(part)
                if keep:
                    chunks.append(part)
            after, named = os.fstat(fd), os.stat(path, follow_symlinks=False)
            need(meta(before) == meta(after) == meta(named) and size == before.st_size,
                 "stable complete bytes and named/fd identity")
            return (b"".join(chunks) if keep else None,
                    {"pin": {"bytes": size, "sha256": digest.hexdigest()},
                     "metadata": meta(after)})
        finally:
            self.close(fd)

    def make_root(self, path):
        self.tick()
        need(path.parent.resolve(strict=True) == path.parent
             and not path.exists() and not path.is_symlink(), "fresh canonical directory")
        path.mkdir(mode=0o700)
        value = path.stat()
        self.roots[str(path)] = [value.st_dev, value.st_ino]

    def root_same(self, path):
        need(str(path) in self.roots and path.resolve(strict=True) == path,
             "owned output directory")
        value = path.stat()
        need(stat.S_ISDIR(value.st_mode)
             and [value.st_dev, value.st_ino] == self.roots[str(path)], "same output root inode")

    def sync(self, fd):
        self.tick()
        self.bump("fsync_attempts", 1, 1024)
        os.fsync(fd)

    def write_fd(self, fd, raw):
        position = 0
        while position < len(raw):
            self.tick()
            piece = raw[position:position + 65536]
            self.bump("write_attempts", 1, 110000)
            self.bump("write_requested_bytes", len(piece), WRITE_CAP)
            count = os.write(fd, piece)
            need(0 < count <= len(piece), "positive write progress")
            self.bump("written_bytes", count, WRITE_CAP)
            position += count

    def save(self, name, value):
        self.tick()
        need(Path(name).name == name and name not in ("", ".", "..")
             and name not in self.created, "fresh flat output name")
        raw = value if type(value) is bytes else raw_json(value)
        need(0 < len(raw) <= MAX_FILE, "single output size")
        path = ROOT / "run_v1" / name
        self.root_same(path.parent)
        self.created[name] = {"pin": pin(raw), "complete": False}
        fd = self.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW)
        try:
            self.write_fd(fd, raw)
            self.sync(fd)
        finally:
            self.close(fd)
        returned, observed = self.read(path, MAX_FILE)
        need(returned == raw and observed["pin"] == pin(raw), "full persisted output readback")
        self.created[name].update(complete=True, observed=observed)
        return pin(raw)

    def native_event(self, record):
        self.tick()
        need(self.native_count < 32, "fixed load/pass/summary journal bound")
        raw = raw_json(record) + b"\n"
        need(len(raw) <= 4096 and self.native_bytes+len(raw) <= 1<<20,
             "bounded native prefix record and total")
        path = ROOT/"run_v1"/"BENCHMARK_JOURNAL.jsonl"
        if self.native_fd is None:
            self.root_same(path.parent)
            self.native_fd = self.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW)
            self.created["BENCHMARK_JOURNAL.jsonl"] = {"complete":False,"pin":None}
        self.native_journal["attempts"] += 1
        self.write_fd(self.native_fd,raw)
        self.native_digest.update(raw)
        self.native_bytes += len(raw)
        self.native_count += 1
        self.native_journal["records_written"] = self.native_count
        self.sync(self.native_fd)
        self.native_journal["records_fsynced"] = self.native_count

    def close_native_journal(self):
        if self.native_fd is not None:
            fd,self.native_fd = self.native_fd,None
            try:
                self.sync(fd)
            finally:
                self.close(fd)
            _,observed = self.read(ROOT/"run_v1"/"BENCHMARK_JOURNAL.jsonl",1<<20,keep=False)
            need(observed["pin"] == {"bytes":self.native_bytes,
                 "sha256":self.native_digest.hexdigest()}, "whole flushed native prefix")
            self.created["BENCHMARK_JOURNAL.jsonl"].update(
                complete=True,pin=observed["pin"],observed=observed)
        self.native_journal["closed"] = True


def pinned_files(budget, source, freeze):
    out = {}
    need({p.name for p in source.iterdir()} == set(freeze["files"]) | {"SOURCE_FREEZE.json"},
         "exact frozen source namespace")
    for name, expected in sorted(freeze["files"].items()):
        raw, row = budget.read(source / name, 1 << 20)
        need(row["pin"] == expected, "source full pin " + name)
        out[name] = row
    return out
