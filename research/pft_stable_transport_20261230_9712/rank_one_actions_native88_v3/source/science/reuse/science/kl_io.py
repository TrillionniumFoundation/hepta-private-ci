"""Bounded byte identities and deterministic raw NPY/ZIP storage for new KL work."""
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import sys
import zipfile
import io

ROWS = (0, 2502, 4797)
V, D = 50304, 128
JSON_FILE_CAP = 1024**2
METADATA_AGGREGATE_CAP = 1572864
MAX_LOGIT_CALLS = 152
MAX_RAW_STAGE_BYTES = 30663872
MAX_STAGE_NPZ_BYTES = 30668060
MAX_PATCH_NPZ_BYTES = 3802


def require(value, code):
    if not value:
        raise ValueError(code)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def strict_json(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            require(type(key) is str and key not in out, "JSON_DUPLICATE_KEY")
            out[key] = value
        return out
    def constant(_):
        raise ValueError("JSON_NONFINITE_CONSTANT")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def sha_shape(value):
    return type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def read_bound(path, pin, counts, cap=32*1024**2):
    require(type(pin) is dict and set(pin) == {"bytes", "sha256"} and
            type(pin["bytes"]) is int and 0 <= pin["bytes"] <= cap and sha_shape(pin["sha256"]), "FILE_PIN")
    path = Path(path)
    counts["read_attempted"] = counts.get("read_attempted", 0)+1
    before = path.lstat()
    require(path.is_file() and not path.is_symlink() and before.st_size == pin["bytes"], "FILE_TYPE_SIZE")
    with path.open("rb") as stream:
        raw = stream.read(cap+1)
    counts["bytes_returned"] = counts.get("bytes_returned", 0)+len(raw)
    require(len(raw) <= cap, "FILE_READ_CAP")
    after = path.lstat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "FILE_CHANGED_WHILE_READ")
    counts["hash_completed"] = counts.get("hash_completed", 0)+1
    require(identity(raw) == pin, "FILE_IDENTITY")
    counts["read_completed"] = counts.get("read_completed", 0)+1
    return raw


def write_bytes(path, raw, counts, cap):
    require(type(raw) is bytes and len(raw) <= cap, "OUTPUT_BYTE_CAP")
    counts["write_attempted"] = counts.get("write_attempted", 0)+1
    with Path(path).open("xb") as stream:
        written = stream.write(raw)
        counts["bytes_written"] = counts.get("bytes_written", 0)+written
        require(written == len(raw), "OUTPUT_SHORT_WRITE")
        stream.flush()
        os.fsync(stream.fileno())
    counts["write_completed"] = counts.get("write_completed", 0)+1
    return {"path": Path(path).name, **identity(raw)}


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()


def write_json(path, value, counts, cap=JSON_FILE_CAP):
    return write_bytes(path, json_bytes(value), counts, cap)


def fraction_record(value):
    require(type(value) is Fraction, "EXACT_FRACTION_RECORD")
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def json_rationals(value):
    if type(value) is Fraction:
        return fraction_record(value)
    if type(value) in (tuple, list):
        return [json_rationals(x) for x in value]
    if type(value) is dict:
        return {str(k): json_rationals(v) for k, v in value.items()}
    require(type(value) in (str, int, float, bool, type(None)), "JSON_RECORD_TYPE")
    require(type(value) is not float or math.isfinite(value), "JSON_RECORD_FINITE")
    return value


def exact_float_hex(text, positive=False):
    require(type(text) is str and 1 <= len(text) <= 64, "FLOAT_HEX_TEXT")
    value = float.fromhex(text)
    require(math.isfinite(value) and value.hex() == text, "CANONICAL_FINITE_FLOAT_HEX")
    require(not positive or value > 0, "POSITIVE_FLOAT")
    return value


def array_record(array):
    return {"shape": list(array.shape), "dtype": str(array.dtype),
            **identity(array.tobytes(order="C"))}


def array_sha(array):
    return hashlib.sha256(array.tobytes(order="C")).hexdigest()


def outside_bytes(array):
    require(array.ndim == 1 and len(array) == V and str(array.dtype) == "float32", "OUTSIDE_F32_ROW")
    raw, start, pieces = array.tobytes(order="C"), 0, []
    for row in ROWS:
        pieces.append(raw[4*start:4*row])
        start = row+1
    pieces.append(raw[4*start:])
    return b"".join(pieces)


def npy_bytes(array):
    require(sys.byteorder == "little" and str(array.dtype) in ("float32", "int64"), "NPY_NATIVE_LITTLE_DTYPE")
    shape = tuple(int(n) for n in array.shape)
    require(1 <= len(shape) <= 2 and all(1 <= n <= V for n in shape), "NPY_FIXED_SHAPE")
    descr = "<f4" if str(array.dtype) == "float32" else "<i8"
    payload = array.tobytes(order="C")
    require(len(payload) == math.prod(shape)*(4 if descr == "<f4" else 8), "NPY_PAYLOAD_LENGTH")
    header = repr({"descr": descr, "fortran_order": False, "shape": shape}).encode("ascii")
    header += b" "*((-10-len(header)-1) % 16)+b"\n"
    require(10+len(header) <= 128, "NPY_HEADER_BOUND")
    return b"\x93NUMPY\x01\x00"+struct.pack("<H", len(header))+header+payload


def save_npz(path, arrays, counts, kind):
    if kind == "stage":
        require(set(arrays) == {"call_ids", "hidden", "logits"}, "STAGE_KEYS")
        n = len(arrays["call_ids"])
        require(1 <= n <= 32 and arrays["call_ids"].shape == (n,) and
                arrays["hidden"].shape == (n, D) and arrays["logits"].shape == (n, V), "STAGE_SHAPES")
        raw_cap = n*(8+4*D+4*V)
        overhead = 698
    else:
        require(kind == "patch" and set(arrays) == {"row_ids", "rows", "original_rows"}, "PATCH_KEYS")
        require(arrays["row_ids"].shape == (3,) and arrays["rows"].shape == arrays["original_rows"].shape == (3, D), "PATCH_SHAPES")
        raw_cap, overhead = 3096, 706
    keys = ("call_ids", "hidden", "logits") if kind == "stage" else ("row_ids", "rows", "original_rows")
    require(str(arrays[keys[0]].dtype) == "int64" and
            all(str(arrays[k].dtype) == "float32" for k in keys[1:]), "ARRAY_DTYPE_BINDING")
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
        for name in keys:
            info = zipfile.ZipInfo(name+".npy", (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED
            info.extra, info.comment = b"", b""
            archive.writestr(info, npy_bytes(arrays[name]))
    raw = stream.getvalue()
    require(len(raw) <= raw_cap+overhead, "NPZ_RAW_PLUS_HEADER_BOUND")
    record = write_bytes(path, raw, counts, raw_cap+overhead)
    record["arrays"] = {name: array_record(arrays[name]) for name in keys}
    record["raw_payload_bytes"] = raw_cap
    record["header_and_zip_bytes"] = len(raw)-raw_cap
    record["compression"] = "ZIP_STORED"
    return record

