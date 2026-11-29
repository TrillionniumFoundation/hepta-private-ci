"""Exact inverse of four independently qualified Windows recovery source changes.

The physical combined source remains the input to all runtime owner tests. Only
the historical timestamp and retention source projection uses this inverse.
"""
import hashlib
import json
from pathlib import Path
import stat

from datetime_calendar_oracle.custody import require

HISTORY = Path(__file__).with_name("state_platform_source_history_20261129.json")
HISTORY_SHA256 = "452a0b404016cd5bb6fee333f00afa914ff2b9f9248fa80e369708bf92ce432e"
PATHS = frozenset(('codex-rs/state/src/sqlite_recovery.rs', 'codex-rs/state/src/sqlite_recovery_image.rs', 'codex-rs/state/src/sqlite_recovery_windows.rs', 'codex-rs/state/src/sqlite_recovery_windows_tests.rs'))


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}


def history(path=HISTORY):
    path = Path(path).absolute()
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and path.resolve(strict=True) == path,
            "state platform history must be a physical regular file")
    data = path.read_bytes()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_size", "st_mtime_ns", "st_ctime_ns", "st_nlink")
    require(tuple(getattr(before, x) for x in fields) == tuple(getattr(after, x) for x in fields),
            "state platform history changed during capture")
    require(hashlib.sha256(data).hexdigest() == HISTORY_SHA256, "state platform history changed")
    value = json.loads(data)
    require(value["schema"] == "codex.hia.state-platform-source-history.v1"
            and set(value["files"]) == PATHS, "state platform source inventory changed")
    return value


def inverse(path, text):
    if path not in PATHS:
        return text
    row = history()["files"][path]
    require(identity(text.encode()) == row["after"], "unreviewed physical state platform source: " + path)
    original = row["before_text"]
    require(identity(original.encode()) == row["before"], "state platform inverse identity changed: " + path)
    return original
