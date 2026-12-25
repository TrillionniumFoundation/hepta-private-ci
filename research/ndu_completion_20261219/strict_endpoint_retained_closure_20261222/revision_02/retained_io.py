"""Bounded byte reads and create-only verifier reports; no scientific modules."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time

LIMITS = dict(read_bytes=8 << 30, read_attempts=6000, write_bytes=16 << 20,
              output_files=16, fsync_calls=64, metadata_bytes=8 << 20,
              work_seconds=540, failure_seconds=590,
              start_free_bytes=512 << 20, keep_free_bytes=256 << 20)
STAMP = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")


def need(value, name):
    if not value:
        raise ValueError(name)


def same(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a) == set(b) and all(same(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b


def parse(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            need(type(k) is str and k not in result, "unique_JSON_keys")
            result[k] = v
        return result
    def bad(value):
        raise ValueError("nonfinite_JSON:" + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def wire(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def local(name):
    p = Path(name)
    need(type(name) is str and name and not p.is_absolute()
         and str(p) == name and ".." not in p.parts and "\\" not in name,
         "safe_relative_member")
    return p


def pin(value):
    need(type(value) is dict and set(value) == {"bytes", "sha256"}
         and type(value["bytes"]) is int and 0 <= value["bytes"] <= 1 << 30
         and type(value["sha256"]) is str and len(value["sha256"]) == 64
         and all(c in "0123456789abcdef" for c in value["sha256"]), "whole_file_pin")
    return value


def ident(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def stamp(s):
    return tuple(getattr(s, k) for k in STAMP)


def names(root, maximum=5000):
    need(root.is_absolute() and root.resolve(strict=True) == root and root.is_dir(),
         "canonical_closed_tree")
    files, pending, visited = set(), [root], 0
    while pending:
        directory = pending.pop()
        for entry in directory.iterdir():
            visited += 1
            need(visited <= maximum, "bounded_tree_entries")
            mode = entry.lstat().st_mode
            if stat.S_ISDIR(mode):
                pending.append(entry)
            else:
                need(stat.S_ISREG(mode), "ordinary_tree_entry")
                files.add(str(entry.relative_to(root)))
    return files


class IO:
    def __init__(self, root, started, cpu_started, initial):
        self.root, self.started, self.cpu_started = root, started, cpu_started
        self.owned = False
        self.read_attempts = initial["attempts"]
        self.bootstrap = dict(initial)
        self.read_reserved = initial["reserved"]
        self.read_bytes = initial["bytes"]
        self.read_records = []
        self.write_bytes = self.fsync_calls = 0
        self.outputs = {}
        self.cleanup_errors = []

    def check(self, failure=False):
        allowed = LIMITS["failure_seconds"] if failure else LIMITS["work_seconds"]
        need(time.monotonic() - self.started < allowed, "retained_verification_deadline")
        volume = self.root if self.owned else self.root.parent
        info = os.statvfs(volume)
        need(info.f_bavail * info.f_frsize >= LIMITS["keep_free_bytes"],
             "retained_verification_keep_free")
        need(self.read_bytes <= LIMITS["read_bytes"] and self.read_attempts <= LIMITS["read_attempts"]
             and self.write_bytes <= LIMITS["write_bytes"] and len(self.outputs) <= LIMITS["output_files"]
             and self.fsync_calls <= LIMITS["fsync_calls"], "retained_verification_IO_caps")

    def make(self):
        self.check()
        need(self.root.parent.resolve(strict=True) == self.root.parent,
             "owned_output_parent")
        volume = os.statvfs(self.root.parent)
        need(volume.f_bavail * volume.f_frsize >= LIMITS["start_free_bytes"],
             "retained_verification_start_free")
        self.root.mkdir(exist_ok=False)
        self.owned = True
        self.sync_dir(self.root.parent)

    def sync(self, descriptor):
        need(self.fsync_calls < LIMITS["fsync_calls"], "fsync_reserved")
        self.fsync_calls += 1
        os.fsync(descriptor)

    def sync_dir(self, directory):
        descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            self.sync(descriptor)
        finally:
            os.close(descriptor)

    def read(self, path, expected, scope, keep=False, nlink=1):
        self.check()
        expected = pin(expected)
        need(not keep or expected["bytes"] <= LIMITS["metadata_bytes"], "bounded_JSON_document")
        need(self.read_attempts < LIMITS["read_attempts"]
             and self.read_reserved + expected["bytes"] + 1 <= LIMITS["read_bytes"], "read_reserved_before_open")
        self.read_attempts += 1
        self.read_reserved += expected["bytes"] + 1
        record = dict(path=str(path), scope=scope, pin=expected, opened=False,
                      bytes=0, complete=False, index=self.read_attempts)
        self.read_records.append(record)
        began, cpu = time.perf_counter_ns(), time.process_time_ns()
        result, digest = [], hashlib.sha256()
        try:
            need(path.is_absolute() and path.resolve(strict=True) == path, "canonical_read_target")
            before = path.lstat()
            need(stat.S_ISREG(before.st_mode) and before.st_nlink == nlink
                 and before.st_size == expected["bytes"], "ordinary_pinned_read_target")
            with path.open("rb") as stream:
                record["opened"] = True
                need(stamp(os.fstat(stream.fileno())) == stamp(before), "opened_read_identity")
                remaining = expected["bytes"]
                while remaining:
                    self.check()
                    block = stream.read(min(1 << 20, remaining))
                    need(block, "early_file_EOF")
                    remaining -= len(block)
                    record["bytes"] += len(block)
                    self.read_bytes += len(block)
                    digest.update(block)
                    if keep:
                        result.append(block)
                tail = stream.read(1)
                record["bytes"] += len(tail)
                self.read_bytes += len(tail)
                need(tail == b"", "whole_file_EOF")
                need(stamp(os.fstat(stream.fileno())) == stamp(before), "final_opened_identity")
            need(stamp(path.lstat()) == stamp(before), "stable_file_after_read")
            need(digest.hexdigest() == expected["sha256"], "complete_SHA256")
            record["complete"] = True
            self.check()
            return b"".join(result) if keep else expected
        except BaseException as error:
            record["failure"] = dict(type=type(error).__name__, message=str(error))
            raise
        finally:
            record.update(wall_ns=time.perf_counter_ns()-began,
                          cpu_ns=time.process_time_ns()-cpu)

    def json(self, path, expected, scope):
        return parse(self.read(path, expected, scope, keep=True))

    def tree(self, root, expected, scope):
        need(type(expected) is dict and 0 < len(expected) <= 2000, "bounded_expected_tree")
        for name, value in expected.items():
            local(name)
            pin(value)
        need(names(root) == set(expected), "exact_tree_before:" + scope)
        actual = {n: self.read(root/local(n), p, scope) for n, p in sorted(expected.items())}
        need(names(root) == set(expected), "exact_tree_after:" + scope)
        return actual

    def save(self, name, value, failure=False):
        need(self.owned and str(local(name)) == name and "/" not in name,
             "own_flat_create_only_report")
        self.check(failure)
        raw = wire(value)
        need(len(self.outputs) < LIMITS["output_files"] and name not in self.outputs
             and self.write_bytes + len(raw) <= LIMITS["write_bytes"], "output_reserved")
        path = self.root/name
        with path.open("xb") as stream:
            written = stream.write(raw)
            self.write_bytes += written
            need(written == len(raw), "complete_report_write")
            stream.flush()
            self.sync(stream.fileno())
        self.outputs[name] = ident(raw)
        self.sync_dir(self.root)
        self.check(failure)
        return self.outputs[name]

    def report(self):
        return dict(limits=LIMITS, read_attempts=self.read_attempts,
                    read_reserved_bytes=self.read_reserved, actual_read_bytes=self.read_bytes,
                    write_bytes=self.write_bytes, fsync_calls=self.fsync_calls,
                    complete_reads=self.bootstrap["attempts"]+sum(r["complete"] for r in self.read_records),
                    bootstrap_reads_are_in_totals=True,
                    cleanup_errors=self.cleanup_errors,
                    wall_ns=int((time.monotonic()-self.started)*1e9),
                    cpu_ns=time.process_time_ns()-self.cpu_started)
