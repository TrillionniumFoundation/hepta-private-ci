"""Fixed first gate for one Owner and one zero-forward MiniLM load observation."""
from hashlib import sha256
from pathlib import Path, PurePosixPath
import importlib
import json
import os
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-minilm-runtime-observation-282018167c22-v4")
SOURCE = ROOT / "source_v1"
BOOT = {"started_monotonic": time.monotonic(), "opens": 0, "requested_bytes": 0, "returned_bytes": 0,
        "files": {}, "cleanup_errors": []}


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def stamp(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid, s.st_nlink,
            s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def read(path, cap):
    need(time.monotonic() < BOOT_DEADLINE and path.is_absolute()
         and path.resolve(strict=True) == path, "canonical_bootstrap_input")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and 0 <= before.st_size <= cap, "ordinary_bounded_bootstrap_input")
    BOOT["opens"] += 1
    BOOT["requested_bytes"] += before.st_size + 1
    need(BOOT["opens"] <= 36 and BOOT["requested_bytes"] <= 8 << 20,
         "bootstrap_complete_IO_cap")
    stream, primary = None, None
    try:
        stream = os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb")
        need(stamp(os.fstat(stream.fileno())) == stamp(before), "boot_open_identity")
        raw = stream.read(before.st_size + 1)
        BOOT["returned_bytes"] += len(raw)
        need(len(raw) == before.st_size and stamp(os.fstat(stream.fileno())) == stamp(before),
             "complete_bootstrap_read")
    except BaseException as exc:
        primary = exc
        raise
    finally:
        if stream is not None:
            try:
                stream.close()
            except BaseException as exc:
