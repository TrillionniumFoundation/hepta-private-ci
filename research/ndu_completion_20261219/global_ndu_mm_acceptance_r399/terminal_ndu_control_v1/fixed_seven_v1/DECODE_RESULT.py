"""Data-only inverse of RUN_OWNER's exact JSON. Never imports the solver."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
from fractions import Fraction

CAP = 16 << 20


def hexadecimal(text, positive=False):
    if type(text) is not str or len(text) > 260:
        raise ValueError("bounded exact hexadecimal integer required")
    value = int(text, 16)
    if hex(value) != text or value.bit_length() > 1024 or (positive and value <= 0):
        raise ValueError("canonical hexadecimal integer required")
    return value


def decode(value, depth=0):
    if depth > 128:
        raise ValueError("retained wire nesting")
    if value is None or type(value) in (str, bool):
        return value
    if type(value) is int:
        if abs(value) > (1 << 53) - 1:
            raise ValueError("large integer must use exact hex wrapper")
        return value
    if type(value) is list:
        return [decode(v, depth + 1) for v in value]
    if type(value) is not dict:
        raise TypeError("unsupported retained JSON value")
    keys = set(value)
    if keys == {"numerator_hex", "denominator_hex"}:
        n = hexadecimal(value["numerator_hex"])
        d = hexadecimal(value["denominator_hex"], positive=True)
        result = Fraction(n, d)
        if (result.numerator, result.denominator) != (n, d):
            raise ValueError("retained rational not reduced")
        return result
    if keys == {"integer_hex"}:
        return hexadecimal(value["integer_hex"])
    if keys == {"bytes_hex", "bytes", "sha256"}:
        raw = bytes.fromhex(value["bytes_hex"])
        if raw.hex() != value["bytes_hex"] or len(raw) != value["bytes"]:
            raise ValueError("retained binary length or canonical encoding")
        if hashlib.sha256(raw).hexdigest() != value["sha256"]:
            raise ValueError("retained binary pin")
        return raw
    if keys == {"integer_keyed_mapping"}:
        rows = value["integer_keyed_mapping"]
        if type(rows) is not list:
            raise ValueError("integer mapping rows")
        result = {}
        for pair in rows:
            if type(pair) is not list or len(pair) != 2 or type(pair[0]) is not int or pair[0] in result:
                raise ValueError("integer mapping key")
            result[pair[0]] = decode(pair[1], depth + 1)
        return result
    if keys == {"dataclass", "fields"}:
        if type(value["dataclass"]) is not str or type(value["fields"]) is not dict:
            raise ValueError("retained dataclass shape")
        return {"dataclass": value["dataclass"], "fields": decode(value["fields"], depth + 1)}
    return {key: decode(item, depth + 1) for key, item in value.items()}


def load_exact(path, expected_sha256):
    initial = os.lstat(path)
    if not stat.S_ISREG(initial.st_mode) or initial.st_size > CAP:
        raise ValueError("bounded regular result required")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    primary = None
    try:
        before = os.fstat(fd)
        raw = bytearray()
        while True:
            block = os.read(fd, min(65536, CAP + 1 - len(raw)))
            if not block:
                break
            raw.extend(block)
            if len(raw) > CAP:
                raise ValueError("result cap")
        after = os.fstat(fd)
    except BaseException as error:
        primary = error
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if primary is None:
                primary = error
            else:
                primary.add_note("secondary close error: " + type(error).__name__ + ": " + str(error))
    if primary is not None:
        raise primary
    fields = ("st_dev", "st_ino", "st_mode", "st_size", "st_mtime_ns", "st_ctime_ns")
    identity = lambda x: tuple(getattr(x, key) for key in fields)
    if (len(raw) != initial.st_size or identity(initial) != identity(before) or
            identity(before) != identity(after) or identity(after) != identity(os.lstat(path))):
        raise ValueError("result identity or EOF")
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("result whole pin")
    def reject(_value):
        raise ValueError("floating or nonfinite JSON rejected")
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    wire = json.loads(raw, parse_float=reject, parse_constant=reject, object_pairs_hook=pairs)
    return decode(wire)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    result = load_exact(args.path, args.sha256)
    print(json.dumps({"schema": result.get("schema"), "status": result.get("status"),
                      "source": str(args.path), "sha256": args.sha256,
                      "candidate_imports": 0, "candidate_calls": 0}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
