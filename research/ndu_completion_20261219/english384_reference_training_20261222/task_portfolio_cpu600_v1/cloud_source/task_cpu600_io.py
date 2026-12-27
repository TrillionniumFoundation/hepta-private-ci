"""Bounded source/input I/O and child budgets; no changes to provider resource limits."""
import hashlib
import os
from pathlib import Path
import resource
import stat
import time
from task_cpu600_frames import need, pin

READ_BYTES = 512 << 20
WRITE_BYTES = 8 << 20
CALLS = 8192
OPENS = 1024


def metadata(value):
    return {"dev":value.st_dev,"ino":value.st_ino,"mode":value.st_mode,
            "nlink":value.st_nlink,"size":value.st_size,
            "mtime_ns":value.st_mtime_ns,"ctime_ns":value.st_ctime_ns}


class Budget:
    def __init__(self, started, work):
        self.started, self.work = started, work
        self.finalizing = False

    def tick(self, final=False):
        final = final or self.finalizing
        need(time.monotonic()-self.started <= (580 if final else 500),
             "fixed application work/final wall deadline")
        need(time.process_time() <= (540 if final else 500),
             "fixed application CPU reserve under original550/560 limit")

    def bump(self, key, amount, cap):
        value = self.work.get(key,0) + amount
        need(value <= cap, "bounded application I/O:" + key)
        self.work[key] = value

    def open(self, path, flags, mode=0o600):
        self.tick()
        self.bump("open_attempts",1,OPENS)
        fd = os.open(path,flags | os.O_NOFOLLOW,mode)
        self.work["opens"] = self.work.get("opens",0) + 1
        return fd

    def close(self, fd):
        self.work["close_attempts"] = self.work.get("close_attempts",0) + 1
        os.close(fd)
        self.work["closes"] = self.work.get("closes",0) + 1

    def read(self, path, cap, expected=None, keep=True):
        self.tick()
        path = Path(path)
        need(path.is_absolute() and path.resolve(strict=True) == path
             and 0 < cap <= 32 << 20, "canonical bounded regular-file read")
        fd = self.open(path,os.O_RDONLY)
        raw = None
        try:
            before = os.fstat(fd)
            need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap,
                 "regular file length before read")
            sha, chunks, total = hashlib.sha256(), [], 0
            while True:
                self.tick()
                amount = min(65536,cap-total+1)
                need(amount > 0, "bounded complete read with EOF sentinel")
                self.bump("read_attempts",1,CALLS)
                self.bump("read_requested_bytes",amount,READ_BYTES)
                part = os.read(fd,amount)
                total += len(part)
                self.work["read_returned_bytes"] = self.work.get("read_returned_bytes",0)+len(part)
                need(total <= cap, "actual read byte cap")
                if not part:
                    break
                sha.update(part)
                if keep:
                    chunks.append(part)
            after = os.fstat(fd)
            named = os.stat(path,follow_symlinks=False)
            need(metadata(before) == metadata(after) == metadata(named)
                 and total == before.st_size, "stable complete named-file read")
            result = {"bytes":total,"sha256":sha.hexdigest()}
            need(expected is None or expected == result, "whole expected file bytes and SHA")
            if keep:
                raw = b"".join(chunks)
            return raw,{"pin":result,"metadata":metadata(after)}
        finally:
            self.close(fd)

    def write_new(self, path, raw, cap):
        self.tick()
        path = Path(path)
        row = {"intended":pin(raw),"complete":False,"written_bytes":0}
        need(type(raw) is bytes and 0 < len(raw) < cap <= 4 << 20,
             "bounded physical output under unchanged FSIZE")
        need(path.is_absolute() and path.parent.resolve(strict=True) == path.parent
             and not path.exists() and not path.is_symlink(), "fresh owned output")
        fd = self.open(path,os.O_WRONLY | os.O_CREAT | os.O_EXCL)
        try:
            cursor = 0
            while cursor < len(raw):
                self.tick()
                part = raw[cursor:cursor+65536]
                self.bump("write_attempts",1,CALLS)
                self.bump("write_requested_bytes",len(part),WRITE_BYTES)
                amount = os.write(fd,part)
                need(0 < amount <= len(part), "whole-file write progress")
                cursor += amount
                row["written_bytes"] += amount
                self.work["written_bytes"] = self.work.get("written_bytes",0) + amount
            self.bump("fsync_attempts",1,128)
            os.fsync(fd)
        finally:
            self.close(fd)
        actual, observed = self.read(path,cap,row["intended"])
        need(actual == raw, "complete create-only output readback")
        row.update(complete=True,actual=observed)
        return row

    def sync_directory(self, path):
        fd = self.open(Path(path),os.O_RDONLY | os.O_DIRECTORY)
        try:
            self.bump("fsync_attempts",1,128)
            os.fsync(fd)
        finally:
            self.close(fd)

    def observe_resources(self):
        self.tick()
        return {"cpu_seconds":time.process_time(),
                "elapsed_seconds":time.monotonic()-self.started,
                "maxrss_platform_units":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "rlimits":{name:list(resource.getrlimit(getattr(resource,name)))
                           for name in ("RLIMIT_CPU","RLIMIT_AS","RLIMIT_FSIZE","RLIMIT_NOFILE","RLIMIT_CORE")},
                "nice":os.getpriority(os.PRIO_PROCESS,0),
                "affinity":sorted(os.sched_getaffinity(0))}
