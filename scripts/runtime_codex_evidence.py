"""Bounded, descriptor-bound input for runtime.codex qualification evidence."""

import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import stat

MAX_JSON_BYTES = 2 * 1024 * 1024
MAX_FILE_BYTES = 64 * 1024 * 1024
MAX_EVIDENCE_BYTES = 512 * 1024 * 1024


class EvidenceError(ValueError):
    pass


def canonical(value: object) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def exact_object(value: object, fields: set[str], label: str) -> dict:
    if not isinstance(value, dict) or set(value) != fields:
        raise EvidenceError(f"{label} has missing or unknown fields")
    return value


def bounded_text(value: object, label: str, limit: int = 256) -> str:
    if (
        not isinstance(value, str)
        or not 1 <= len(value) <= limit
        or any(ord(character) < 32 or ord(character) == 127 for character in value)
    ):
        raise EvidenceError(f"{label} is missing or out of bounds")
    return value


def integer(
    value: object, label: str, *, minimum: int = 1, maximum: int = 2**64 - 1
) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise EvidenceError(f"{label} is outside its integer bounds")
    return value


def hex_digest(value: object, label: str, length: int = 64) -> str:
    if (
        not isinstance(value, str)
        or re.fullmatch(rf"[0-9a-f]{{{length}}}", value) is None
        or set(value) == {"0"}
    ):
        raise EvidenceError(f"{label} is not a nonzero {length}-character digest")
    return value


def relative_path(value: object) -> str:
    value = bounded_text(value, "evidence path", 1024)
    path = PurePosixPath(value)
    if (
        not path.parts
        or path.is_absolute()
        or path.as_posix() != value
        or any(part in (".", "..") for part in path.parts)
        or "\\" in value
    ):
        raise EvidenceError("evidence path is not a canonical relative path")
    return value


def open_directory(path: Path) -> int:
    """Walk every absolute parent without following symlinks, including root."""
    if not path.is_absolute() or ".." in path.parts:
        raise EvidenceError("evidence root must be an absolute path")
    descriptor = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        for part in path.parts[1:]:
            child = os.open(
                part,
                os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                dir_fd=descriptor,
            )
            os.close(descriptor)
            descriptor = child
        return descriptor
    except BaseException:
        os.close(descriptor)
        raise


def read_beneath(root: Path, relative: str, maximum: int = MAX_FILE_BYTES) -> bytes:
    """Read one stable regular file; parent symlinks and hard-link aliases reject."""
    parts = PurePosixPath(relative_path(relative)).parts
    descriptor = open_directory(root)
    try:
        for part in parts[:-1]:
            child = os.open(
                part,
                os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                dir_fd=descriptor,
            )
            os.close(descriptor)
            descriptor = child
        child = os.open(
            parts[-1],
            os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC,
            dir_fd=descriptor,
        )
        with os.fdopen(child, "rb") as stream:
            before = os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
                raise EvidenceError("evidence must be a regular file with one link")
            if before.st_size > maximum:
                raise EvidenceError("evidence exceeds its byte bound")
            data = stream.read(maximum + 1)
            after = os.fstat(stream.fileno())
            fields = (
                "st_dev",
                "st_ino",
                "st_size",
                "st_mtime_ns",
                "st_ctime_ns",
                "st_nlink",
            )
            if (
                len(data) != before.st_size
                or len(data) > maximum
                or any(getattr(before, name) != getattr(after, name) for name in fields)
            ):
                raise EvidenceError("evidence changed while being read")
            return data
    finally:
        os.close(descriptor)


def json_bytes(data: bytes) -> object:
    if len(data) > MAX_JSON_BYTES:
        raise EvidenceError("JSON exceeds its byte bound")

    def pairs(values):
        result = {}
        for key, value in values:
            if key in result:
                raise EvidenceError("JSON contains a duplicate object key")
            result[key] = value
        return result

    def constant(_value):
        raise EvidenceError("JSON contains a non-finite numeric token")

    def finite_float(value):
        result = float(value)
        if not math.isfinite(result):
            raise EvidenceError("JSON contains a non-finite number")
        return result

    return json.loads(
        data, object_pairs_hook=pairs, parse_constant=constant, parse_float=finite_float
    )


def load_json(path: Path) -> object:
    path = path.absolute()
    return json_bytes(read_beneath(path.parent, path.name, MAX_JSON_BYTES))


def inventory_entry(root: Path, relative: str, maximum: int = MAX_FILE_BYTES) -> dict:
    data = read_beneath(root, relative, maximum)
    return {"path": relative, "bytes": len(data), "sha256": digest(data)}


def verify_entry(root: Path, entry: object, maximum: int = MAX_FILE_BYTES) -> bytes:
    entry = exact_object(entry, {"path", "bytes", "sha256"}, "evidence entry")
    relative = relative_path(entry["path"])
    integer(entry["bytes"], "evidence bytes", minimum=0, maximum=maximum)
    hex_digest(entry["sha256"], "evidence digest")
    data = read_beneath(root, relative, maximum)
    if len(data) != entry["bytes"] or digest(data) != entry["sha256"]:
        raise EvidenceError("retained evidence differs from its exact byte binding")
    return data
