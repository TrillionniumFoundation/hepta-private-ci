"""Shared bounded IO for the two unexecuted, ROOT-supervised natural-bank stages."""
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import resource
import stat
import time

IDS = ("P03_26", "P26_30", "P28_23", "P32_07", "P02_13", "P11_21", "P04_26", "P07_18",
       "P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105")
MODES = ("text", "image", "audio", "video")
EXTS = ("txt", "png", "wav", "avi")
MANIFEST_GIT = "da04c042773e088f0e6a4d17b158d497e5c135c6"
MANIFEST_SHA = "0314e1f1ddef85a20be36131f64d56b3260a69198ade64211c5bbb7a0161f4ed"
LOCK_SHA = "d42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623"
API_SHA = "b3b4a48986789f62fd96c7318e324c26409473c512776d7c19dc0624a2c5378b"
MODEL_REV = "f9972ac22e696a105c482202646979e33e4b5a1e"
GET_SOURCE_SHA = "d6f723b9a77ee5dde761025fee150089031f471fb57d61b46a50c7c26a80f854"


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def pairs(items):
    out = {}
    for key, value in items:
        need(key not in out, "duplicate JSON key")
        out[key] = value
    return out


def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def root_path(value):
    p = Path(value)
    need(p.is_absolute() and p.resolve() == p and p.is_dir(), "canonical existing root")
    return p


def child(root, name):
    need(type(name) is str and name and not name.startswith("/") and
         all(v not in ("", ".", "..") for v in name.split("/")), "relative path")
    p = root
    for part in name.split("/"):
        p /= part
        need(not p.is_symlink(), "symlink input")
    return p


def token(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def read(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        before = os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "bounded regular input")
        raw = f.read(cap+1)
        need(len(raw) == before.st_size and token(before) == token(os.fstat(f.fileno())),
             "input changed while read")
    return raw


def checked(root, item, cap):
    need(set(item) == {"name", "bytes", "sha256"} and type(item["bytes"]) is int,
         "exact file identity record")
    raw = read(child(root, item["name"]), cap)
    need(len(raw) == item["bytes"] and sha(raw) == item["sha256"], "file identity")
    return raw


def hash_file(path, cap, check, expected=None, with_md5=False):
    h, md5, n = hashlib.sha256(), hashlib.md5(usedforsecurity=False), 0
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        before = os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "hash input bound")
        while True:
            check()
            raw = f.read(1024*1024)
            if not raw:
                break
            n += len(raw)
            need(n <= cap, "hash input grew")
            h.update(raw)
            if with_md5:
                md5.update(raw)
        need(n == before.st_size and token(before) == token(os.fstat(f.fileno())), "hash input changed")
    value = {"bytes": n, "sha256": h.hexdigest()}
    if with_md5:
        value["md5"] = md5.hexdigest()
    need(expected is None or value == expected, "full original file hash mismatch")
    return value


def environment(raw):
    need(sha(raw) == LOCK_SHA, "frozen V6 runtime lock")
    lock = parse(raw)
    actual = {d.metadata["Name"].lower().replace("_", "-").replace(".", "-"): d.version
              for d in importlib.metadata.distributions() if d.metadata.get("Name")}
    need(lock["schema"] == "hepta.encoder.environment-lock.v1" and
         platform.python_version() == lock["python"] and actual == lock["packages"],
         "exact installed runtime versions")
    need(platform.system() == "Linux" and len(os.sched_getaffinity(0)) == 1, "one Linux CPU")
    return lock


class Output:
    def __init__(self, path, seconds, limit):
        self.root = Path(path)
        need(self.root.is_absolute() and self.root.resolve() == self.root and
             math.isfinite(seconds) and 0 < seconds <= 576, "fresh root / ROOT remaining duration")
        self.root.mkdir(parents=False, exist_ok=False)
        self.start, self.deadline = time.monotonic(), time.monotonic()+seconds
        self.files, self.bytes, self.limit = [], 0, limit
        self.pending = None

    def check(self):
        need(time.monotonic() < self.deadline, "cooperative phase deadline")

    def put(self, name, raw, cap, final=False):
        if not final:
            self.check()
        need(type(raw) is bytes and len(raw) <= cap and
             self.bytes+len(raw) <= self.limit-(0 if final else 262144), "output byte bound")
        path = child(self.root, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.pending = name
        with path.open("xb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        item = {"name": name, "bytes": len(raw), "sha256": sha(raw)}
        self.files.append(item)
        self.bytes += len(raw)
        self.pending = None
        return item

    def json(self, name, value, cap=65536, final=False):
        return self.put(name, canonical(value), cap, final)

    def finish(self, report):
        use = resource.getrusage(resource.RUSAGE_SELF)
        report.update(completed_files=list(self.files), completed_file_bytes=self.bytes,
                      pending_output=self.pending, wall_seconds=time.monotonic()-self.start,
                      cpu_user_seconds=use.ru_utime, cpu_system_seconds=use.ru_stime,
                      cpu_seconds=use.ru_utime+use.ru_stime,
                      reported_process_peak_rss_bytes=use.ru_maxrss*1024,
                      rss_scope="Linux process high-water mark, not exclusive working memory")
        return self.json("result.json", report, 262144, final=True)
