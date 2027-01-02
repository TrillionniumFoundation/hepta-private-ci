"""Fixed-menu private evidence I/O; no candidate imports or arithmetic."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import traceback

MIB = 1 << 20
SOURCE_NAMES = (
    "cell_terminal_law.py", "cell_global_mm_adapter.py", "mm_acceptance.py",
    "joint_moment_state.py", "test_cell_global_mm_adapter.py",
    "retained_qualification.py", "qualification_io.py", "RUN_OWNER.py",
)


def bounded_text(text, cap):
    raw = text.encode("utf-8", "backslashreplace")
    return {"text": raw[:cap].decode("utf-8", "replace"), "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(), "complete": len(raw) <= cap}


def describe(error):
    return {"module": type(error).__module__, "type": type(error).__name__,
            "message": bounded_text(str(error), 4096),
            "traceback": bounded_text("".join(traceback.format_exception(error)), 16384),
            "owner_io": getattr(error, "owner_io", None)}


def encode(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode()


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def cap_for(name):
    if name.startswith("sources/") and name[8:] in SOURCE_NAMES:
        return 32768
    if name in ("CONFIG.original.json", "START.json"):
        return 32768
    if name in ("PYTHON.before.json", "PYTHON.after.json", "SOURCES.before.json", "SOURCES.after.json"):
        return 65536
    if name in ("WORKER_RESULT.json", "LAUNCHER_RESULT.json"):
        return MIB
    if name in ("CHILD.stdout", "CHILD.stderr"):
        return MIB
    match = re.fullmatch(r"calls/(\d{2})\.(INPUT|OUTCOME)\.json", name)
    if match and int(match[1]) < 30:
        return MIB
    match = re.fullmatch(r"methods/(\d{2})\.json", name)
    if match and int(match[1]) < 8:
        return 65536
    raise ValueError("unlisted evidence name: " + name)


def read_regular(path, cap, *, allow_hardlinks=False):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    first = None
    try:
        before = os.fstat(fd)
        if (not stat.S_ISREG(before.st_mode) or before.st_size > cap
                or (not allow_hardlinks and before.st_nlink != 1)):
            raise ValueError("bounded single-link regular file required")
        chunks, size = [], 0
        while True:
            block = os.read(fd, min(65536, cap + 1 - size))
            if not block:
                break
            size += len(block)
            if size > cap:
                raise ValueError("read byte cap")
            chunks.append(block)
        after = os.fstat(fd)
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_nlink", "st_mode", "st_uid")
        if any(getattr(before, field) != getattr(after, field) for field in fields):
            raise ValueError("file changed during read")
        result = (b"".join(chunks), {field: str(getattr(after, field)) for field in fields})
    except BaseException as error:
        first = error
    try:
        os.close(fd)
    except BaseException as error:
        if first is None:
            first = error
        else:
            first.owner_io = {"read_close_secondary": describe(error)}
    if first is not None:
        raise first
    return result


class Evidence:
    def __init__(self, root):
        self.root = Path(root)
        meta = os.lstat(self.root)
        if not stat.S_ISDIR(meta.st_mode) or meta.st_uid != os.geteuid() or stat.S_IMODE(meta.st_mode) != 0o700:
            raise ValueError("private task evidence root required")
        self.writes = []

    def put(self, name, raw):
        limit = cap_for(name)
        if type(raw) is not bytes or len(raw) > limit:
            raise ValueError("evidence byte cap: " + name)
        row = {"name": name, "requested": len(raw), "written": 0,
               "complete": False, "first_error": None, "secondary_errors": []}
        self.writes.append(row)
        fd, first = None, None
        try:
            fd = os.open(self.root / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            while row["written"] < len(raw):
                written = os.write(fd, raw[row["written"]:])
                if written <= 0:
                    raise OSError("zero evidence write")
                row["written"] += written
            os.fsync(fd)
        except BaseException as error:
            first = error
            row["first_error"] = describe(error)
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                except BaseException as error:
                    if first is None:
                        first, row["first_error"] = error, describe(error)
                    else:
                        row["secondary_errors"].append(describe(error))
        if first is None:
            directory = None
            try:
                directory = os.open((self.root / name).parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
                os.fsync(directory)
                saved, identity = read_regular(self.root / name, limit)
                if saved != raw:
                    raise ValueError("evidence readback mismatch")
                row.update(pin(raw), identity=identity)
            except BaseException as error:
                first, row["first_error"] = error, describe(error)
            finally:
                if directory is not None:
                    try:
                        os.close(directory)
                    except BaseException as error:
                        if first is None:
                            first, row["first_error"] = error, describe(error)
                        else:
                            row["secondary_errors"].append(describe(error))
        if first is not None:
            first.owner_io = dict(row)
            raise first
        row["complete"] = True
        return dict(row)

    def census(self):
        rows, total = [], 0
        for directory, dirs, files in os.walk(self.root, followlinks=False):
            for name in dirs:
                path = Path(directory) / name
                meta = os.lstat(path)
                if (not stat.S_ISDIR(meta.st_mode) or meta.st_uid != os.geteuid()
                        or stat.S_IMODE(meta.st_mode) != 0o700
                        or path.relative_to(self.root).as_posix() not in ("sources", "calls", "methods")):
                    raise ValueError("unexpected evidence directory")
            for name in sorted(files):
                path = Path(directory) / name
                relative = path.relative_to(self.root).as_posix()
                raw, identity = read_regular(path, cap_for(relative))
                if int(identity["st_uid"]) != os.geteuid() or stat.S_IMODE(int(identity["st_mode"])) != 0o600:
                    raise ValueError("private file mode/owner mismatch")
                total += len(raw)
                rows.append({"name": relative, **pin(raw), "identity": identity})
        if total > 72 * MIB or len(rows) > 96:
            raise ValueError("complete evidence aggregate cap")
        return {"files": sorted(rows, key=lambda row: row["name"]), "bytes": total}
