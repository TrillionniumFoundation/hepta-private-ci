"""Bounded canonical records and durable non-overwrite artifact publication."""
import hashlib
import json
import os
from pathlib import Path
import tempfile


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(data):
    if type(data) is not bytes:
        raise TypeError("immutable bytes required")
    return hashlib.sha256(data).hexdigest()


def identifier(value):
    if (type(value) is not str or not 1 <= len(value) <= 96 or not value.isascii()
            or not value[0].isalnum() or any(not (c.isalnum() or c in "_.:/-") for c in value)):
        raise ValueError("bounded complete ASCII identifier required")
    return value


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("exact bounded integer required")
    return value


def digest(value):
    if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("complete lowercase SHA-256 required")
    return value


def unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON field")
        result[key] = value
    return result


def decode(raw, budget=131072):
    if type(raw) is not bytes or len(raw) > budget:
        raise ValueError("bounded complete canonical bytes required")
    value = json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite JSON")))
    if canonical(value) != raw:
        raise ValueError("noncanonical record")
    return value


def identity(data):
    return dict(bytes=len(data), sha256=sha(data))


def syncdir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_bytes(path, data):
    path = Path(path)
    if type(data) is not bytes:
        raise TypeError("immutable bytes required")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix="."+path.name+".pending-", dir=path.parent)
    primary = None
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
        syncdir(path.parent)
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.unlink(temporary)
            syncdir(path.parent)
        except BaseException as cleanup:
            if primary is None:
                raise
            primary.add_note("durable publication cleanup also failed: "+repr(cleanup))


def save(path, value):
    write_bytes(path, canonical(value))


def fail_save(path, error):
    try:
        save(path, dict(type=type(error).__name__, error=str(error),
            rule="retain original intent; no automatic execution retry"))
    except BaseException as secondary:
        error.add_note("failure record save also failed: "+repr(secondary))
