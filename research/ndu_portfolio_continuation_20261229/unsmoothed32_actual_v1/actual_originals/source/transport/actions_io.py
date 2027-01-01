"""Bounded create-only evidence with the original exception retained in memory."""
import hashlib
import json
import os
from pathlib import Path
import stat
from transport_limits import CAPS

FILE_CAP = CAPS["science_file_bytes"]
TOTAL_CAP = CAPS["actual_bytes"]
COUNT_CAP = CAPS["actual_files"]


def error_record(error, tb):
    try:
        frames = []
        while tb is not None and len(frames) < 32:
            code = tb.tb_frame.f_code
            frames.append({"file": code.co_filename[-240:], "function": code.co_name[:120],
                           "line": tb.tb_lineno})
            tb = tb.tb_next
        return {"type": type(error).__name__[:120], "module": type(error).__module__[:120],
                "frames": frames, "traceback_truncated": tb is not None,
                "arbitrary_exception_message_not_formatted": True}
    except BaseException:
        return {"diagnostic_unavailable": True}


class Failure:
    def __init__(self):
        self.primary = self.tb = self.stage = None
        self.secondary = []
        self.secondary_unrecorded = 0

    def remember(self, stage, error):
        if self.primary is None:
            self.primary, self.tb, self.stage = error, error.__traceback__, stage
        else:
            try:
                if len(self.secondary) < 32:
                    self.secondary.append({"stage": stage, "error": error_record(error, error.__traceback__)})
                else:
                    self.secondary_unrecorded += 1
                try:
                    self.primary.add_note("secondary " + stage + ": " + type(error).__name__)
                except BaseException:
                    pass
            except BaseException:
                pass

    def attempt(self, stage, function):
        try:
            return function()
        except BaseException as error:
            self.remember(stage, error)
            return None

    def record(self):
        return {"primary_stage": self.stage,
                "primary": None if self.primary is None else error_record(self.primary, self.tb),
                "secondary": self.secondary, "secondary_unrecorded": self.secondary_unrecorded}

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
    failure, raw = Failure(), None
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
        failure.remember("file.read", error)
    finally:
        failure.attempt("file.close", lambda: os.close(fd))
    failure.raise_first()
    return raw


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def identity(path, limit=FILE_CAP):
    return pin(bounded_read(path, limit))


def raw_json(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False,
                       separators=(",", ":")) + "\n").encode("ascii")


def put(root, relative, value, limit=524288):
    return write_bytes(root, relative, raw_json(value), limit)


def write_bytes(root, relative, raw, limit=4194304):
    path = exact_path(root, relative, must_exist=False)
    if type(raw) is not bytes or len(raw) > limit:
        raise ValueError("TRANSPORT_RECORD_CAP")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    failure = Failure()
    try:
        view = memoryview(raw)
        while view:
            written = os.write(fd, view)
            if written <= 0:
                raise OSError("SHORT_RECORD_WRITE")
            view = view[written:]
        os.fsync(fd)
    except BaseException as error:
        failure.remember("record.write", error)
    finally:
        failure.attempt("record.close", lambda: os.close(fd))
    failure.raise_first()
    actual = identity(path, limit)
    if actual != pin(raw):
        raise ValueError("RECORD_READBACK")
    return {"path": relative, **actual}


def inventory(root):
    rows, entries, total = [], 0, 0
    for path in sorted(Path(root).rglob("*")):
        entries += 1
        if entries > COUNT_CAP + 96:
            raise ValueError("OUTPUT_ENTRY_CAP")
        mode = path.lstat().st_mode
        if not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
            raise ValueError("OUTPUT_SPECIAL_FILE")
        if stat.S_ISREG(mode):
            name = path.relative_to(root).as_posix()
            exact_path(root, name)
            row = {"path": name, **identity(path)}
            rows.append(row)
            total += row["bytes"]
            if len(rows) > COUNT_CAP or total > TOTAL_CAP:
                raise ValueError("OUTPUT_COUNT_OR_TOTAL_BYTES")
    return rows, total
