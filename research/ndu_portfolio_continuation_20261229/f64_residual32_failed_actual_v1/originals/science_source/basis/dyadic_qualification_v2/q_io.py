"""Bounded exact wire, create-only originals and first-exception retention."""

import hashlib
import json
import os
import stat
import time
import traceback
from fractions import Fraction
from pathlib import Path
from .q_contract import ALLOWED_NAMES, FILE_LIMIT, MAX_FILES, TOTAL_LIMIT, record_limit


def require(condition: bool, code: str) -> None:
    if condition is not True:
        raise ValueError(code)


def identity(path: Path) -> dict:
    require(stat.S_ISREG(path.lstat().st_mode), "REGULAR_FILE_REQUIRED")
    data = read_bytes(path)
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def wire(value, bits: int, typed_sequences: bool = False, depth: int = 0):
    require(depth <= 32, "WIRE_DEPTH")
    if type(value) is Fraction:
        require(value.denominator > 0 and value.numerator.bit_length() <= bits
                and value.denominator.bit_length() <= bits, "WIRE_FRACTION_BITS")
        return {"n": format(value.numerator, "x"), "d": format(value.denominator, "x")}
    if value is None or type(value) in (str, bool, int):
        if type(value) is int:
            require(value.bit_length() <= 256, "WIRE_NON_FRACTION_INTEGER")
        if type(value) is str:
            require(len(value) <= 32768, "WIRE_STRING")
        return value
    if type(value) in (tuple, list):
        items = [wire(x, bits, typed_sequences, depth + 1) for x in value]
        return {"type": type(value).__name__, "items": items} if typed_sequences else items
    if type(value) is dict:
        require(all(type(k) is str for k in value), "WIRE_KEYS")
        return {k: wire(v, bits, typed_sequences, depth + 1) for k, v in value.items()}
    raise TypeError("UNSUPPORTED_WIRE_TYPE:" + type(value).__name__)


def encoded(value: dict) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def safe_error(exc: BaseException) -> dict:
    result = {"module": type(exc).__module__, "type": type(exc).__name__}
    try:
        result["message"] = str(exc)[:4096]
    except BaseException:
        result["message"] = "EXCEPTION_MESSAGE_UNAVAILABLE"
    try:
        result["traceback"] = "".join(traceback.format_exception(
            type(exc), exc, exc.__traceback__))[-8192:]
    except BaseException:
        result["traceback"] = "EXCEPTION_TRACEBACK_UNAVAILABLE"
    return result


class Failure:
    def __init__(self):
        self.error = None
        self.traceback = None
        self.secondary = []

    def remember(self, exc: BaseException, phase: str) -> None:
        if self.error is None:
            self.error, self.traceback = exc, exc.__traceback__
        else:
            try:
                self.secondary.append({"phase": phase, "error": safe_error(exc)})
            except BaseException:
                pass

    def attempt(self, phase: str, action) -> None:
        try:
            action()
        except BaseException as exc:
            self.remember(exc, phase)

    def reraise(self) -> None:
        if self.error is not None:
            if self.secondary:
                try:
                    BaseException.add_note(self.error, "Secondary diagnostics: " + json.dumps(self.secondary))
                except BaseException:
                    pass
            raise self.error.with_traceback(self.traceback)


def binary_io(path: Path, mode: str, data=None):
    failure, stream, result = Failure(), None, None
    try:
        stream = path.open(mode)
        if data is None:
            result = stream.read(FILE_LIMIT + 1)
        else:
            written = stream.write(data)
            require(written == len(data), "SHORT_WRITE")
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException as exc:
        failure.remember(exc, "file_io")
    if stream is not None:
        failure.attempt("file_close", stream.close)
    failure.reraise()
    return result


def read_bytes(path: Path) -> bytes:
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_size <= FILE_LIMIT, "BOUNDED_REGULAR_READ")
    data = binary_io(path, "rb")
    require(len(data) == info.st_size and len(data) <= FILE_LIMIT, "READ_SIZE_CHANGED")
    return data


class Writer:
    def __init__(self, root: Path, checkpoint):
        self.root, self.checkpoint = root, checkpoint
        self.sequence = 0
        self.total = 0
        self.count = 0
        self.root.mkdir(mode=0o700, parents=False, exist_ok=False)

    def write(self, name: str, value: dict, emergency: bool = False) -> dict:
        return self.raw(name, encoded(value), emergency)

    def raw(self, name: str, data: bytes, emergency: bool = False) -> dict:
        if not emergency:
            self.checkpoint()
        require(type(data) is bytes, "RAW_BYTES_REQUIRED")
        require(len(data) <= record_limit(name), "ARTIFACT_BYTES:" + name)
        require(self.total + len(data) <= TOTAL_LIMIT, "TOTAL_ARTIFACT_BYTES")
        require(self.count + 1 <= MAX_FILES, "TOTAL_ARTIFACT_FILES")
        path = self.root / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.count += 1
        self.total += len(data)
        binary_io(path, "xb", data)
        require(read_bytes(path) == data, "ARTIFACT_READBACK:" + name)
        if not emergency:
            self.checkpoint()
        return {"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

    def event(self, value: dict) -> None:
        self.checkpoint()
        name = "CALL_EVENTS.jsonl"
        path = self.root / name
        data = encoded({"sequence": self.sequence, "monotonic_ns": time.monotonic_ns(), **value})
        prior = path.stat().st_size if path.exists() else 0
        require(prior + len(data) <= record_limit(name), "EVENT_BYTES")
        require(self.total + len(data) <= TOTAL_LIMIT, "TOTAL_ARTIFACT_BYTES")
        if prior == 0:
            require(self.count + 1 <= MAX_FILES, "TOTAL_ARTIFACT_FILES")
        if prior == 0:
            self.count += 1
        self.total += len(data)
        binary_io(path, "xb" if prior == 0 else "ab", data)
        self.sequence += 1
        self.checkpoint()

    def inventory(self, emergency: bool = False) -> list[dict]:
        rows = []
        for path in sorted(self.root.rglob("*")):
            if not emergency:
                self.checkpoint()
            mode = path.lstat().st_mode
            if stat.S_ISDIR(mode):
                continue
            name = path.relative_to(self.root).as_posix()
            require(name in ALLOWED_NAMES and stat.S_ISREG(mode), "ARTIFACT_SET")
            pin = identity(path)
            require(pin["bytes"] <= record_limit(name), "ARTIFACT_FILE_CAP")
            rows.append({"path": name, **pin})
        require(len(rows) <= MAX_FILES, "ARTIFACT_FILE_COUNT")
        require(sum(row["bytes"] for row in rows) <= TOTAL_LIMIT, "ARTIFACT_TOTAL_CAP")
        return rows

    def manifest(self, status: str) -> dict:
        rows = self.inventory()
        require(not any(r["path"] == "SCIENCE_MANIFEST.json" for r in rows), "MANIFEST_ALREADY_EXISTS")
        base = sum(r["bytes"] for r in rows)
        value = {"schema": "hepta.dyadic-qualification.manifest.v2",
                 "status_before_final_flush": status, "final_acceptance_requires_exit_zero": True,
                 "members": rows, "self_bytes": 0, "inclusive_bytes": base,
                 "inclusive_files": len(rows) + 1, "self_sha256": None,
                 "self_digest_authority": "external collector after ECHILD"}
        for _ in range(16):
            size = len(encoded(value))
            if size == value["self_bytes"]:
                break
            value["self_bytes"], value["inclusive_bytes"] = size, base + size
        require(len(encoded(value)) == value["self_bytes"], "MANIFEST_FIXED_POINT")
        pin = self.write("SCIENCE_MANIFEST.json", value)
        require(sum(r["bytes"] for r in self.inventory()) == value["inclusive_bytes"], "MANIFEST_INCLUSIVE_BYTES")
        return pin
