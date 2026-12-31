"""Small local capture; no dispatcher, remote API, or model interfaces."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

TASK = "objective-clock-semantics-reference-29c21622-v1"
RECORD_CAP, TOTAL_CAP, STREAM_CAP = 128 << 10, 8 << 20, 2 << 20


def need(ok, text):
    if ok is not True:
        raise ValueError(text)


def encode(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def parse(raw):
    def pairs(items):
        d = {}
        for k, v in items:
            need(k not in d, "Duplicate JSON key")
            d[k] = v
        return d
    def reject(_):
        raise ValueError("JSON floats/nonfinite constants forbidden")
    return json.loads(raw.decode(), object_pairs_hook=pairs, parse_float=reject, parse_constant=reject)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def same(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a) == set(b) and all(same(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return type(a) in (str, int, bool, type(None)) and a == b


def token(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_nlink]


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def read(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        s = os.fstat(fd)
        need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_size <= cap, "Bounded original")
        chunks = []
        left = cap + 1
        while left:
            b = os.read(fd, min(left, 65536))
            if not b:
                break
            chunks.append(b); left -= len(b)
        raw = b"".join(chunks)
        need(len(raw) == s.st_size and len(raw) <= cap and token(os.fstat(fd)) == token(s),
             "Complete stable original and EOF")
        return raw, token(s)
    finally:
        os.close(fd)


class Clock:
    def __init__(self):
        self.started = time.monotonic()
        self.deadline = None
        self.phase, self.alarm = "initialization", None
        for s in (signal.SIGALRM, signal.SIGXCPU, signal.SIGXFSZ):
            signal.signal(s, self.work_alarm)
        remaining = self.started + 10 - time.monotonic()
        if remaining <= 0:
            self.work_alarm(signal.SIGALRM, None)
        signal.setitimer(signal.ITIMER_REAL, remaining)
        for r, lim in ((resource.RLIMIT_CPU, (10, 15)), (resource.RLIMIT_AS, (128 << 20,) * 2),
                       (resource.RLIMIT_FSIZE, (4 << 20,) * 2), (resource.RLIMIT_NOFILE, (64, 64))):
            resource.setrlimit(r, lim)
        cpus = os.sched_getaffinity(0)
        need(bool(cpus), "Available CPU")
        os.sched_setaffinity(0, {min(cpus)})
        if os.getpriority(os.PRIO_PROCESS, 0) < 15:
            os.setpriority(os.PRIO_PROCESS, 0, 15)

    def hard(self, _s, _f):
        os._exit(124)

    def close(self):
        end = min(self.started + 15, time.monotonic() + 5)
        self.deadline = end if self.deadline is None else min(end, self.deadline)
        for s in (signal.SIGALRM, signal.SIGXCPU, signal.SIGXFSZ):
            signal.signal(s, self.hard)
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            os._exit(124)
        signal.setitimer(signal.ITIMER_REAL, remaining)

    def work_alarm(self, number, _frame):
        phase = self.phase
        self.close()
        if self.alarm is None:
            self.alarm = {"signal": int(number), "phase": phase, "observed_ns": time.monotonic_ns()}
        raise TimeoutError("Work bound reached")


class Capture:
    def __init__(self, args, mode, clock):
        self.clock, self.mode = clock, mode
        self.created = False
        self.source = Path(__file__).resolve().parent
        self.out = Path(args.out)
        need(self.out.is_absolute() and str(self.out) == str(self.out.resolve())
             and self.out != self.source and self.source not in self.out.parents
             and self.out not in self.source.parents,
             "Independent canonical output")
        if mode == "reader":
            producer = Path(args.producer)
            need(producer.is_absolute() and str(producer) == str(producer.resolve())
                 and producer != self.out and producer not in self.out.parents
                 and self.out not in producer.parents, "Separate producer and reader")
        self.reservation = (0, frozenset(), {})
        self.fds, self.complete = {}, {}
        self.source_sha = args.source_sha
        self.before = self.snapshot(args.source_sha)
        review, _ = read(args.review, 65536)
        need(pin(review)["sha256"] == args.review_sha, "Exact root review")
        r = parse(review)
        need(set(r) == {"schema", "approved", "mode", "task", "source_manifest_sha256", "producer"}
             and r["schema"] == "objective-clock-root-review-v1" and r["approved"] is True
             and r["task"] == TASK and r["mode"] == mode
             and r["source_manifest_sha256"] == args.source_sha, "Root-only approval")
        if mode == "producer":
            need(r["producer"] is None, "No inherited producer actual")
        else:
            origin = r["producer"]
            need(type(origin) is dict and set(origin) == {"path", "index_sha256", "receipt_sha256"}
                 and origin["path"] == args.producer, "Root-bound producer identity")
            need(all(type(origin[k]) is str and len(origin[k]) == 64 and
                     all(c in "0123456789abcdef" for c in origin[k])
                     for k in ("index_sha256", "receipt_sha256")), "Actual producer SHA256")
        self.root_review = r
        self.out.mkdir(mode=0o700)
        self.created = True
        sync_directory(self.out.parent)
        self.put("SOURCE_BEFORE.json", encode(self.before))
        self.put("ROOT_REVIEW.original.json", review)
        manifest_raw, manifest_token = read(self.source / "SOURCE_MANIFEST.json", 65536)
        need(same({"pin": pin(manifest_raw), "token": manifest_token},
                  self.before["SOURCE_MANIFEST.json"]), "Same bounded original source manifest")
        self.put("SOURCE_MANIFEST.original.json", manifest_raw)

    @property
    def reserved(self):
        return self.reservation[0]

    @property
    def names(self):
        return self.reservation[1]

    @property
    def lengths(self):
        return self.reservation[2]

    def snapshot(self, expected):
        raw, state = read(self.source / "SOURCE_MANIFEST.json", 65536)
        need(pin(raw)["sha256"] == expected, "Frozen source manifest")
        mf = parse(raw)
        need(type(mf["files"]) is dict and len(mf["files"]) <= 32, "Source count")
        need({p.name for p in self.source.iterdir()} == set(mf["files"]) | {"SOURCE_MANIFEST.json"},
             "Exact flat source namespace")
        rows = {"SOURCE_MANIFEST.json": {"pin": pin(raw), "token": state}}
        for name, expected_pin in sorted(mf["files"].items()):
            need(type(name) is str and name not in ("", ".", "..") and "/" not in name, "Source name")
            b, t = read(self.source / name, 128 << 10)
            need(same(pin(b), expected_pin), "Every source byte and exact pin type")
            rows[name] = {"pin": pin(b), "token": t}
        return rows

    def write(self, name, raw, append=False):
        need(type(name) is str and name not in ("", ".", "..") and "/" not in name
             and "\x00" not in name and type(raw) is bytes and len(raw) <= RECORD_CAP,
             "Complete bounded record")
        need(append or name not in self.names, "Create-only output")
        need(self.reserved + len(raw) <= TOTAL_CAP and len(self.names | {name}) <= 16, "Output reservation")
        length = self.lengths.get(name, 0) + len(raw)
        need(length <= (STREAM_CAP if append else RECORD_CAP), "File cap")
        # Publish one complete, nonrefundable reservation before any filesystem write.
        self.reservation = (self.reserved + len(raw), self.names | {name},
                            {**self.lengths, name: length})
        if name not in self.fds:
            self.fds[name] = os.open(self.out / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            os.fchmod(self.fds[name], 0o600)
        fd = self.fds[name]
        view = memoryview(raw)
        while view:
            n = os.write(fd, view)
            need(n > 0, "Complete write")
            view = view[n:]
        os.fsync(fd)
        sync_directory(self.out)
        if not append:
            self.complete[name] = pin(raw)

    def put(self, name, raw):
        self.write(name, raw)

    def line(self, name, obj):
        self.write(name, encode(obj), append=True)

    def finish(self, result):
        self.clock.close()
        after = self.snapshot(self.source_sha)
        need(same(after, self.before), "Source unchanged")
        self.put("SOURCE_AFTER.json", encode(after))
        self.put("RESULT.json", encode(result))
        for name in self.names:
            raw, _ = read(self.out / name, STREAM_CAP)
            self.complete[name] = pin(raw)
        self.put("INDEX.json", encode({"files": dict(self.complete), "reserved_bytes": self.reserved}))
        self.put("RECEIPT.json", encode({"passed": True, "mode": self.mode, "task": TASK,
                  "source_manifest_sha256": self.source_sha, "index": self.complete["INDEX.json"]}))
        sync_directory(self.out)
        print(json.dumps({"passed": True, "mode": self.mode, "result": self.complete["RESULT.json"],
                          "index": self.complete["INDEX.json"]}, sort_keys=True), flush=True)

    def failure(self, error):
        self.clock.close()
        self.put("FAILURE_PREFIX.json", encode({"passed": False, "mode": self.mode,
                 "error_type": type(error).__name__, "message": str(error), "alarm": self.clock.alarm,
                 "phase": self.clock.phase, "elapsed_ns": int((time.monotonic() - self.clock.started) * 10**9),
                 "reserved_bytes": self.reserved, "names": sorted(self.names),
                 "complete_nonstream_files": self.complete}))
