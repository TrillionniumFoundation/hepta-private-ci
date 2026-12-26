"""Complete create-only metadata/original writes; no numerical imports."""
import json
import os
from pathlib import Path


def write_all(fd, raw):
    if type(raw) is not bytes:
        raise TypeError("The complete immutable byte payload is required")
    position = 0
    while position < len(raw):
        count = os.write(fd, memoryview(raw)[position:])
        if type(count) is not int or not 0 < count <= len(raw)-position:
            raise OSError("Invalid or zero-progress write return")
        position += count


def write_bytes(path, raw):
    path = Path(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        write_all(fd, raw)
        os.fsync(fd)
    finally:
        os.close(fd)
    if path.read_bytes() != raw:
        raise OSError("The complete written bytes differ on readback")


def write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode("utf-8")
    write_bytes(path, raw)


def report_error(errors, stage, error):
    record = {"stage": stage, "type": type(error).__name__, "message": str(error)}
    errors.append(record)
    try:
        write_all(2, (json.dumps({"finalization_error": record}, sort_keys=True)+"\n").encode())
    except BaseException:
        pass
    return record
