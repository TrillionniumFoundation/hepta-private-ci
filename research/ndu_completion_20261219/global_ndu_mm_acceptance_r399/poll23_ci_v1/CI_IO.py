"""Bounded CI metadata and transport evidence; never import candidate code."""
import hashlib
import json
import os
from pathlib import Path
import stat
import traceback

RUN_KEY = "ndu-r399-cell-mm-poll23-github-282018-v1"
BASE = "research/ndu_completion_20261219/global_ndu_mm_acceptance_r399/poll23_ci_v1"
WORKFLOW = ".github/workflows/hepta-r399-poll23-once.yml"
MARKER = BASE + "/RUN_ONCE.json"
PACKET_SHA = "08ed39a9cc7184082ca417d5302bb077dc781e2ed913a167edcebe251252ce49"
PACKET_BYTES = 397093
MIB = 1 << 20
EXTRA_CAP = 4063232
ALL_CAP = 128 * MIB

def encode(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False) + "\n").encode()

def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def identity(meta):
    keys = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_size", "st_mtime_ns", "st_ctime_ns")
    return {key: str(getattr(meta, key)) for key in keys}

def read(path, cap, allow_links=False):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    first, parts, count = None, [], 0
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size > cap or (not allow_links and before.st_nlink != 1):
            raise ValueError("bounded regular evidence source required")
        while True:
            block = os.read(fd, min(65536, cap + 1 - count))
            if not block:
                break
            parts.append(block)
            count += len(block)
            if count > cap:
                raise ValueError("read cap")
        after = os.fstat(fd)
        if identity(before) != identity(after):
            raise ValueError("source changed during complete read")
        result = b"".join(parts), identity(after)
    except BaseException as error:
        first = error
    try:
        os.close(fd)
    except BaseException as error:
        if first is None:
            first = error
        else:
            first.add_note("read close secondary: " + repr(error))
    if first is not None:
        raise first
    return result

def bounded(text, cap):
    raw = text.encode("utf-8", "backslashreplace")
    return {"prefix": raw[:cap].decode("utf-8", "replace"), **pin(raw), "complete": len(raw) <= cap}

def describe(error):
    return {"module": type(error).__module__, "type": type(error).__name__,
            "message": bounded(str(error), 4096),
            "traceback": bounded("".join(traceback.format_exception(error)), 16384),
            "write_state": getattr(error, "write_state", None)}

def put(path, raw, cap):
    if type(raw) is not bytes or len(raw) > cap:
        raise ValueError("fixed metadata byte cap")
    fd, first, count, secondary = None, None, 0, []
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        while count < len(raw):
            written = os.write(fd, raw[count:])
            if written <= 0:
                raise OSError("zero metadata write")
            count += written
        os.fsync(fd)
    except BaseException as error:
        first = error
    if fd is not None:
        try:
            os.close(fd)
        except BaseException as error:
            if first is None:
                first = error
            else:
                secondary.append(describe(error))
    if first is None:
        directory = None
        try:
            directory = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            os.fsync(directory)
            if read(path, cap)[0] != raw:
                raise ValueError("complete metadata readback mismatch")
        except BaseException as error:
            first = error
        if directory is not None:
            try:
                os.close(directory)
            except BaseException as error:
                if first is None:
                    first = error
                else:
                    secondary.append(describe(error))
    if first is not None:
        first.write_state = {"path": str(path), "requested": len(raw), "written": count,
                             "complete": False, "secondary_errors": secondary}
        raise first
    return pin(raw)

def root_path():
    parent = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    return parent / "ndu-r399-poll23-github-v1"

def private_root(root):
    meta = os.lstat(root)
    if not stat.S_ISDIR(meta.st_mode) or meta.st_uid != os.geteuid() or stat.S_IMODE(meta.st_mode) != 0o700:
        raise ValueError("private CI task root required")

def census(root):
    rows, total, extra = [], 0, 0
    for directory, dirs, files in os.walk(root, followlinks=False):
        for name in dirs:
            path = Path(directory) / name
            meta = os.lstat(path)
            if not stat.S_ISDIR(meta.st_mode) or meta.st_uid != os.geteuid() or stat.S_IMODE(meta.st_mode) != 0o700:
                raise ValueError("private evidence directories required")
        for name in sorted(files):
            path = Path(directory) / name
            relative = path.relative_to(root).as_posix()
            raw, meta = read(path, 64 * MIB)
            if int(meta["st_uid"]) != os.geteuid() or stat.S_IMODE(int(meta["st_mode"])) != 0o600:
                raise ValueError("private evidence file required")
            total += len(raw)
            if not relative.startswith("task/actual/"):
                extra += len(raw)
            rows.append({"path": relative, **pin(raw), "identity": meta})
    if total > ALL_CAP or extra > EXTRA_CAP:
        raise ValueError("CI artifact aggregate or metadata reserve exceeded")
    return {"files": sorted(rows, key=lambda r: r["path"]), "bytes": total, "extra_bytes": extra}
