"""Exact two-file platform source projection for the historical external-clock oracle."""
import hashlib
import json
from pathlib import Path
import stat
from datetime_calendar_oracle.custody import require

HISTORY = Path(__file__).with_name("external_clock_platform_source_history_20261129.json")
HISTORY_SHA256 = "f6d3ab281e9d59cb5837e9011444a891171bc87b17b1ce006757615d26ece7de"
PATHS = frozenset(('codex-rs/app-server/tests/suite/v2/thread_resume_permission_environment_tests.rs', 'codex-rs/app-server/tests/suite/v2/turn_start.rs'))

def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}

def history():
    path = HISTORY.absolute()
    a = path.lstat()
    require(stat.S_ISREG(a.st_mode) and path.resolve(strict=True) == path,
            "clock platform history must be a physical regular file")
    data = path.read_bytes()
    b = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_size", "st_mtime_ns", "st_ctime_ns", "st_nlink")
    require(tuple(getattr(a, k) for k in fields) == tuple(getattr(b, k) for k in fields),
            "clock platform history changed during capture")
    require(hashlib.sha256(data).hexdigest() == HISTORY_SHA256, "clock platform history changed")
    value = json.loads(data)
    require(value["schema"] == "codex.hia.external-clock-platform-source-history.v1"
            and set(value["files"]) == PATHS, "clock platform history inventory changed")
    return value

def project(path, data):
    if path not in PATHS:
        return data, None
    row = history()["files"][path]
    require(identity(data) == row["after"], "unreviewed physical clock platform source: " + path)
    restored = row["before_text"].encode()
    require(identity(restored) == row["before"], "clock platform inverse identity changed: " + path)
    return restored, {"path": path, "physical": identity(data), "historical_projection": identity(restored),
                      "history_sha256": HISTORY_SHA256}
