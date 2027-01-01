"""Bounded pinned input and create-only evidence IO; no Tensor/model imports."""
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import os
import stat

FILE_CAP = 4 * 1024 * 1024
REPORT_CAP = 64 * 1024 * 1024


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def pin(value):
    if (type(value) is not dict or set(value) != {"bytes", "sha256"}
            or type(value["bytes"]) is not int or not 0 <= value["bytes"] <= FILE_CAP
            or type(value["sha256"]) is not str or len(value["sha256"]) != 64
            or any(c not in "0123456789abcdef" for c in value["sha256"])):
        raise ValueError("canonical bounded byte identity")
    return value


def snapshot(s):
    return {name: getattr(s, "st_" + name) for name in
            ("dev", "ino", "mode", "uid", "gid", "nlink", "size", "mtime_ns", "ctime_ns")}


def secondary(journal, scope, error):
    journal.setdefault("secondary_errors", []).append(dict(
        scope=scope, type=type(error).__name__, message=str(error)[:1024]))


def close_preserving(fd, primary, journal, scope):
    try:
        os.close(fd)
    except BaseException as error:
        secondary(journal, scope, error)
        if primary is None:
            raise
        primary.add_note(scope + ": " + type(error).__name__ + ": " + str(error)[:512])


def read_pinned(path, expected, journal, private=True):
    """Retain a failed raw prefix; complete reads return bytes plus full metadata."""
    if type(journal) is not dict or journal:
        raise ValueError("fresh input journal")
    journal.update(path=str(path), status="STARTED", bytes_read=0, secondary_errors=[])
    fd, primary, pieces = None, None, []
    try:
        pin(expected)
        p = Path(path)
        if not p.is_absolute():
            raise ValueError("absolute input path")
        first = os.lstat(p)
        journal["before"] = snapshot(first)
        if (not stat.S_ISREG(first.st_mode) or first.st_nlink != 1
                or first.st_uid != os.getuid() or first.st_size > FILE_CAP
                or (private and stat.S_IMODE(first.st_mode) & 0o077)):
            raise ValueError("owned regular bounded input with fixed link count")
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
        if snapshot(os.fstat(fd)) != snapshot(first):
            raise ValueError("input changed before open")
        while True:
            chunk = os.read(fd, min(65536, FILE_CAP + 1 - journal["bytes_read"]))
            if not chunk:
                break
            pieces.append(chunk)
            journal["bytes_read"] += len(chunk)
            if journal["bytes_read"] > FILE_CAP:
                raise ValueError("input byte cap")
        raw = b"".join(pieces)
        journal["observed"] = identity(raw)
        journal["after"] = snapshot(os.fstat(fd))
        journal["path_after"] = snapshot(os.lstat(p))
        if (len(raw) != first.st_size or journal["observed"] != expected
                or journal["after"] != journal["before"]
                or journal["path_after"] != journal["before"]):
            raise ValueError("complete input identity changed")
        journal["status"] = "COMPLETE"
        return raw
    except BaseException as error:
        primary = error
        journal.update(status="FAILED", first_error=dict(
            type=type(error).__name__, message=str(error)[:1024]),
            retained_prefix=b"".join(pieces))
        raise
    finally:
        if fd is not None:
            try:
                close_preserving(fd, primary, journal, "input_close")
            except BaseException as error:
                journal.update(status="FAILED", first_error=dict(
                    type=type(error).__name__, message=str(error)[:1024]),
                    retained_prefix=b"".join(pieces))
                raise


def parse_json(raw):
    from decimal import Decimal

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON member")
            result[key] = value
        return result

    def bad_constant(value):
        raise ValueError("nonfinite JSON constant: " + value)

    if type(raw) is not bytes or len(raw) > FILE_CAP:
        raise ValueError("bounded JSON bytes")
    return json.loads(raw, object_pairs_hook=pairs, parse_float=Decimal,
                      parse_constant=bad_constant)


def exact_json(value):
    if type(value) is Fraction:
        return dict(numerator_hex=hex(value.numerator), denominator_hex=hex(value.denominator))
    if type(value) is bytes:
        return dict(byte_length=len(value), sha256=hashlib.sha256(value).hexdigest(), hex=value.hex())
    raise TypeError("unsupported evidence value: " + type(value).__name__)


def write_json(path, value, journal, cap=REPORT_CAP):
    """No overwrite. A write/flush/fsync error leaves the actual partial file."""
    if type(journal) is not dict or journal:
        raise ValueError("fresh output journal")
    if type(cap) is not int or not 1 <= cap <= REPORT_CAP:
        raise ValueError("output cap")
    journal.update(status="STARTED", path=str(path), bytes_written=0, secondary_errors=[])
    fd, parent, primary = None, None, None
    digest = hashlib.sha256()
    try:
        p = Path(path)
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        encoder = json.JSONEncoder(default=exact_json, sort_keys=True, separators=(",", ":"),
                                   ensure_ascii=True, allow_nan=False)
        for piece in encoder.iterencode(value):
            raw = piece.encode("ascii")
            if journal["bytes_written"] + len(raw) > cap:
                raise ValueError("output byte cap")
            offset = 0
            while offset < len(raw):
                count = os.write(fd, raw[offset:])
                if count <= 0:
                    raise OSError("nonprogressing output write")
                digest.update(raw[offset:offset + count])
                offset += count
                journal["bytes_written"] += count
        os.fsync(fd)
        journal["file_fsync_completed"] = True
        parent = os.open(p.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        os.fsync(parent)
        journal["parent_fsync_completed"] = True
        journal.update(status="COMPLETE", sha256=digest.hexdigest())
        return dict(bytes=journal["bytes_written"], sha256=digest.hexdigest())
    except BaseException as error:
        primary = error
        journal.update(status="FAILED", prefix_sha256=digest.hexdigest(), first_error=dict(
            type=type(error).__name__, message=str(error)[:1024]))
        raise
    finally:
        for descriptor, scope in ((parent, "parent_close"), (fd, "output_close")):
            if descriptor is not None:
                try:
                    close_preserving(descriptor, primary, journal, scope)
                except BaseException as error:
                    if primary is None:
                        primary = error
                        journal.update(status="FAILED", first_error=dict(
                            type=type(error).__name__, message=str(error)[:1024]))
                    else:
                        secondary(journal, scope, error)
        if primary is not None and journal.get("file_fsync_completed") and journal["status"] == "FAILED":
            # Exceptions from finally must not convert a completed write into a success.
            if journal.get("first_error", {}).get("type") == type(primary).__name__:
                raise primary
