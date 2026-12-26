"""Create-only English384 reference sources; no candidate execution.
Success requires original H0 plus final stdout and the pinned receipt. The receipt
precedes its own final close; any later close/error makes stdout/H fail.
"""
import hashlib
import json
import os
from pathlib import PurePosixPath
import stat
import sys
import time

ROOT = "/home/qian-qi/.cache/ndu-english384-reference-282018167c22-v1"
PARENT = "/home/qian-qi/.cache"
LEAF = "ndu-english384-reference-282018167c22-v1"
SOURCE = ROOT + "/source_v1"
AUTH_NAME = "AUTH.reference.json"
RECEIPT_NAME = "MATERIALIZATION_RECEIPT.json"
BUNDLE_PIN = {"bytes": 241901, "sha256": "19ab3bc2441b086b73f3c2973ea5765974494bbdcc9cf6713bac87cfbde062d6"}
FREEZE_PIN = {"bytes": 3382, "sha256": "535aab32804e521ae760ea35d4c42167e926940014f38ee7aaeb58399fa548a1"}
AUTH_TEMPLATE_PIN = {"bytes": 2806, "sha256": "5d23296641aadb3dea6952f182b941a585de26d49cb6aed6f2cf2c4d430b2b1e"}
INPUT_CAP, READ_CAP, WRITE_CAP = 1 << 20, 4 << 20, 512 << 10
READ_CALL_CAP, WRITE_CALL_CAP, OPEN_CAP = 2048, 256, 512
FSYNC_CAP, STAT_CAP, LIST_CAP, LIVE_FD_CAP = 128, 4096, 128, 16
SOURCE_BYTES, SOURCE_COUNT, PY_COUNT = 222792, 23, 14
START = time.monotonic()
WORK_END, FINAL_END = START + 90, START + 110
IO = {"read_requested_bytes": 0, "read_returned_bytes": 0, "read_calls": 0,
      "write_bytes": 0, "write_calls": 0, "opens": 0, "close_attempts": 0,
      "closes": 0, "fsyncs": 0, "stats": 0, "listings": 0, "peak_owned_fds": 0}
CLEANUP, LIVE, DIRS = [], {}, {}
STATE = {"schema": "hepta.english384.create-only-materialization.v1",
    "materialization_complete": False, "first_error": None, "errors": [],
    "bundle": BUNDLE_PIN, "freeze": FREEZE_PIN, "authority": None,
    "source_publication": None, "compile_only": [], "created": [],
    "root_before": None, "readbacks": {}, "source_files": SOURCE_COUNT,
    "source_bytes": SOURCE_BYTES, "candidate_exec": False, "candidate_import": False,
    "network": False, "subprocesses": 0, "models": 0, "fits": 0,
    "old13_replayed": False, "run_v1_created": False,
    "receipt_is_not_sufficient_without_final_H_and_stdout": True}


def need(ok, rule):
    if not ok:
        raise ValueError(rule)


def clock(deadline):
    need(time.monotonic() < deadline, "absolute_materialization_deadline")


def err(exc):
    row = {"type": type(exc).__name__, "message": str(exc)[:2000]}
    if STATE["first_error"] is None:
        STATE["first_error"] = row
    if len(STATE["errors"]) < 64:
        STATE["errors"].append(row)


def unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "duplicate_JSON_key")
        out[key] = value
    return out


def decode(raw):
    return json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=unique,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite_JSON")))


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii") + b"\n"


def same(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a) == set(b) and all(same(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def hexval(value, width):
    return (type(value) is str and len(value) == width
            and set(value) <= set("0123456789abcdef") and value != "0" * width)


def stamp(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid,
            s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def stated(name, parent=None):
    need(IO["stats"] < STAT_CAP, "stat_cap")
    IO["stats"] += 1
    return os.stat(name, dir_fd=parent, follow_symlinks=False)


def absent(name, parent):
    try:
        stated(name, parent)
    except FileNotFoundError:
        return
    raise ValueError("create_only_target_already_exists:" + name)


def opened(name, flags, mode=0o600, parent=None):
    need(IO["opens"] < OPEN_CAP and len(LIVE) < LIVE_FD_CAP, "explicit_open_cap")
    IO["opens"] += 1
    fd = os.open(name, flags | os.O_NOFOLLOW | os.O_CLOEXEC, mode, dir_fd=parent)
    need(fd not in LIVE, "unique_owned_descriptor")
    LIVE[fd] = str(name)
    IO["peak_owned_fds"] = max(IO["peak_owned_fds"], len(LIVE))
    return fd


def closed(fd, primary=None):
    if fd is None:
        return primary
    need(fd in LIVE, "only_once_owned_descriptor_close")
    label = LIVE.pop(fd)
    IO["close_attempts"] += 1
    try:
        os.close(fd)
        IO["closes"] += 1
    except BaseException as exc:
        CLEANUP.append({"descriptor": label, "type": type(exc).__name__,
                        "message": str(exc)[:1000]})
        return primary if primary is not None else exc
    return primary


def synced(fd):
    need(IO["fsyncs"] < FSYNC_CAP, "fsync_cap")
    IO["fsyncs"] += 1
    os.fsync(fd)


def listed(fd):
    need(IO["listings"] < LIST_CAP, "directory_listing_cap")
    IO["listings"] += 1
    names = os.listdir(fd)
    need(len(names) <= 64 and len(set(names)) == len(names), "bounded_directory_entries")
    return sorted(names)


def ordinary_directory(fd, private=False):
    s = os.fstat(fd)
    need(stat.S_ISDIR(s.st_mode), "ordinary_open_directory")
    if private:
        need(s.st_uid == os.geteuid() and stat.S_IMODE(s.st_mode) == 0o700,
             "owned_private_directory_mode")
    return stamp(s)


def ordinary_file(s, length):
    need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1
         and s.st_uid == os.geteuid() and stat.S_IMODE(s.st_mode) == 0o600
         and s.st_size == length, "owned_mode600_single_link_regular_file")


def read_bytes(fd, amount, deadline):
    clock(deadline)
    need(0 < amount <= 65536 and IO["read_calls"] < READ_CALL_CAP
         and IO["read_requested_bytes"] + amount <= READ_CAP, "reserved_read_cap")
    IO["read_calls"] += 1
    IO["read_requested_bytes"] += amount
    raw = os.read(fd, amount)
    IO["read_returned_bytes"] += len(raw)
    return raw


def stdin_bytes():
    raw = bytearray()
    while True:
        part = read_bytes(0, min(65536, INPUT_CAP + 1 - len(raw)), WORK_END)
        raw.extend(part)
        need(len(raw) <= INPUT_CAP, "whole_stdin_cap")
        if not part:
            return bytes(raw)


