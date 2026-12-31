"""Bounded create-only Dyadic evidence; reviewed first-error I/O is preserved."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time
import traceback

FILE_CAP = 2097152
TOTAL_CAP = 50331648
COUNT_CAP = 128


def error_record(error, tb):
    try:
        return {"type": type(error).__name__, "message": str(error)[:1024],
                "traceback": "".join(traceback.format_exception(type(error), error, tb))[-8192:]}
    except BaseException as diagnostic:
        return {"type": type(error).__name__, "message": "<diagnostic unavailable>",
                "traceback": None, "diagnostic_error": type(diagnostic).__name__}


class Failure:
    def __init__(self):
        self.primary = None
        self.tb = None
        self.stage = None
        self.secondary = []

    def remember(self, stage, error):
        if self.primary is None:
            self.primary, self.tb, self.stage = error, error.__traceback__, stage
        else:
            try:
                self.secondary.append({"stage": stage,
                    "error": error_record(error, error.__traceback__)})
            except BaseException:
                pass

    def record(self):
        return {"primary_stage": self.stage,
                "primary": None if self.primary is None else error_record(self.primary, self.tb),
                "secondary": self.secondary}

    def raise_first(self):
        if self.primary is not None:
            raise self.primary.with_traceback(self.tb)


def exact_path(root, relative, must_exist=True):
    if (type(relative) is not str or not relative or len(relative) > 240
            or not relative.isascii() or relative.startswith("/")
            or any(p in ("", ".", "..") for p in relative.split("/"))):
        raise ValueError("BOUNDED_RELATIVE_PATH")
    root = Path(root).resolve(strict=True)
    path = root / relative
    for current in (path, *path.parents):
        if current == root.parent:
            break
        if current.is_symlink():
            raise ValueError("SYMLINK_NOT_ALLOWED")
    if not path.resolve(strict=must_exist).is_relative_to(root):
        raise ValueError("PATH_ESCAPE")
    return path


def bounded_read(path, limit=FILE_CAP):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    primary = tb = None
    raw = None
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("REGULAR_FILE_REQUIRED")
        pieces, total = [], 0
        while True:
            chunk = os.read(fd, min(65536, limit + 1 - total))
            if not chunk:
                break
            total += len(chunk)
            if total > limit:
                raise ValueError("FILE_BYTE_CAP")
            pieces.append(chunk)
        raw = b"".join(pieces)
    except BaseException as error:
        primary, tb = error, error.__traceback__
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if primary is None:
                primary, tb = error, error.__traceback__
            else:
                try:
                    primary.add_note("secondary file.close: " + type(error).__name__)
                except BaseException:
                    pass
    if primary is not None:
        raise primary.with_traceback(tb)
    return raw


def identity(path, limit=FILE_CAP):
    raw = bounded_read(path, limit)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def raw_json(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       allow_nan=False, separators=(",", ":")) + "\n").encode("ascii")


def put(root, relative, value):
    path = exact_path(root, relative, must_exist=False)
    raw = raw_json(value)
    if len(raw) > FILE_CAP:
        raise ValueError("TRANSPORT_RECORD_CAP")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    primary = tb = None
    try:
        view = memoryview(raw)
        while view:
            written = os.write(fd, view)
            if written <= 0:
                raise OSError("SHORT_RECORD_WRITE")
            view = view[written:]
        os.fsync(fd)
    except BaseException as error:
        primary, tb = error, error.__traceback__
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if primary is None:
                primary, tb = error, error.__traceback__
            else:
                try:
                    primary.add_note("secondary file.close: " + type(error).__name__)
                except BaseException:
                    pass
    if primary is not None:
        raise primary.with_traceback(tb)
    return {"path": relative, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def inventory(root):
    rows, entries = [], 0
    for path in sorted(Path(root).rglob("*")):
        entries += 1
        if entries > COUNT_CAP + 64:
            raise ValueError("OUTPUT_ENTRY_CAP")
        mode = path.lstat().st_mode
        if stat.S_ISLNK(mode) or not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
            raise ValueError("OUTPUT_SPECIAL_FILE")
        if stat.S_ISREG(mode):
            rows.append({"path": path.relative_to(root).as_posix(), **identity(path)})
            if len(rows) > COUNT_CAP:
                raise ValueError("OUTPUT_FILE_COUNT")
    total = sum(row["bytes"] for row in rows)
    if total > TOTAL_CAP:
        raise ValueError("OUTPUT_TOTAL_BYTES")
    return rows, total

