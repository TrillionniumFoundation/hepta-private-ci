"""Bounded standard-library custody; importing this file performs no analysis."""
import ast
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import struct
import time
import zipfile
from fractions import Fraction

MIB = 1 << 20
ZIP_SHA = "6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e"
ZIP_BYTES = 748086
MAX_RATIONAL_BITS = 4096
MAX_INTERMEDIATE_BITS = 262144
GAMMA = Fraction(99, (1 << 53) - 99)
TINY = Fraction(196, 1 << 1074)
FEATURE_LIMIT = Fraction(1) + Fraction(2, 10**12)
COUNTS = {}
WORK_DEADLINE = None

def require(value, code):
    if not value:
        raise ValueError(code)

def count(key, n=1):
    require(type(n) is int and n >= 0, "NONNEGATIVE_COUNT")
    COUNTS[key] = COUNTS.get(key, 0) + n

def check_time():
    require(WORK_DEADLINE is not None, "DEADLINE_BOUND")
    if time.monotonic() >= WORK_DEADLINE:
        raise TimeoutError("WORK_DEADLINE_NO_RETRY")

def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def json_load(raw):
    require(type(raw) is bytes and len(raw) <= 4 * MIB, "JSON_SIZE")
    def pairs(items):
        out = {}
        for k, v in items:
            require(k not in out, "DUPLICATE_JSON_KEY")
            out[k] = v
        return out
    def bad_constant(value):
        raise ValueError("NONFINITE_JSON_" + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad_constant)

def qwire(value):
    require(type(value) is Fraction, "EXACT_FRACTION")
    require(max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= MAX_INTERMEDIATE_BITS,
            "OUTPUT_INTEGER_BIT_LIMIT")
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}

def json_ready(value):
    if type(value) is Fraction:
        return qwire(value)
    if type(value) is dict:
        return {k: json_ready(v) for k, v in value.items()}
    if type(value) in (tuple, list):
        return [json_ready(v) for v in value]
    require(value is None or type(value) in (str, int, bool, float), "JSON_OUTPUT_TYPE")
    return value

def wire(value):
    return (json.dumps(json_ready(value), sort_keys=True, separators=(",", ":"),
                       allow_nan=False, ensure_ascii=False) + "\n").encode()

def saved_fraction(value, limit=MAX_RATIONAL_BITS):
    require(type(value) is dict and set(value) == {"numerator", "denominator"}, "SAVED_FRACTION_SCHEMA")
    n, d = value["numerator"], value["denominator"]
    require(type(n) is str and type(d) is str and 1 <= len(n) <= 1250 and 1 <= len(d) <= 1250,
            "BOUNDED_DECIMAL_RATIONAL")
    require((n == "0" or n.lstrip("-").isdigit()) and d.isdigit(), "DECIMAL_INTEGER_TEXT")
    ni, di = int(n), int(d)
    require(str(ni) == n and str(di) == d and di > 0, "CANONICAL_DECIMAL_INTEGERS")
    require(max(abs(ni).bit_length(), di.bit_length()) <= limit, "INPUT_INTEGER_BIT_LIMIT")
    out = Fraction(ni, di)
    require(out.numerator == ni and out.denominator == di, "REDUCED_SAVED_RATIONAL")
    count("saved_fraction_objects_decoded")
    return out

def decode_ieee_word(word, width):
    require(type(word) is int and width in (32, 64) and 0 <= word < 1 << width, "FINITE_IEEE_WORD_DOMAIN")
    fbits, ebits, bias = (23, 8, 127) if width == 32 else (52, 11, 1023)
    exponent = (word >> fbits) & ((1 << ebits) - 1)
    require(exponent != (1 << ebits) - 1, "NONFINITE_IEEE_WORD")
    mantissa = word & ((1 << fbits) - 1)
    if exponent:
        mantissa += 1 << fbits
    power = (exponent - bias - fbits) if exponent else (1 - bias - fbits)
    numerator = -mantissa if word >> (width - 1) else mantissa
    return Fraction(numerator << power) if power >= 0 else Fraction(numerator, 1 << -power)

def exact_json_f64(value):
    require(type(value) in (int, float), "ORIGINAL_JSON_NUMBER_NOT_BOOL")
    return decode_ieee_word(struct.unpack("<Q", struct.pack("<d", float(value)))[0], 64)

def stable_read(path, expected=None, maximum=4 * MIB):
    path = Path(path)
    require(path.is_absolute() and not path.is_symlink(), "ABSOLUTE_NONLINK_INPUT")
    for parent in path.parents:
        require(not parent.is_symlink(), "NONLINK_PARENT")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        pre = os.fstat(fd)
        require(stat.S_ISREG(pre.st_mode) and pre.st_nlink == 1 and 0 <= pre.st_size <= maximum,
                "REGULAR_BOUNDED_SINGLE_LINK")
        with os.fdopen(fd, "rb", closefd=False) as f:
            raw = f.read(maximum + 1)
        post, named = os.fstat(fd), path.lstat()
        keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode", "st_nlink")
        require(all(getattr(pre, k) == getattr(post, k) == getattr(named, k) for k in keys), "STABLE_FILE_READ")
        require(len(raw) == pre.st_size, "COMPLETE_FILE_READ")
        if expected is not None:
            require(digest(raw) == expected, "INPUT_BYTE_IDENTITY")
        return raw
    finally:
        os.close(fd)

def create_bytes(path, raw, maximum=4 * MIB):
    require(type(raw) is bytes and len(raw) <= maximum, "OUTPUT_FILE_LIMIT")
    path = Path(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as f:
            require(f.write(raw) == len(raw), "COMPLETE_WRITE")
            f.flush()
            os.fsync(f.fileno())
    finally:
        os.close(fd)
    dfd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(dfd)
    finally:
        os.close(dfd)
    require(stable_read(path, maximum=maximum) == raw, "DURABLE_FILE_READBACK")
    return digest(raw)

def zip_members(raw, member_limit, expanded_limit, flat=False):
    members = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require(not z.comment and 0 < len(z.infolist()) <= member_limit, "BOUNDED_ZIP_MEMBER_COUNT")
        total = 0
        for info in z.infolist():
            check_time()
            name = info.filename
            path = PurePosixPath(name)
            require(name not in members and not path.is_absolute() and ".." not in path.parts
                    and str(path) == name and not info.is_dir(), "UNIQUE_SAFE_ZIP_PATH")
            if flat:
                require(len(path.parts) == 1 and name.endswith(".npy"), "FLAT_NPZ_ARRAY")
            mode = (info.external_attr >> 16) & 0xffff
            require(stat.S_IFMT(mode) in (0, stat.S_IFREG) and not info.flag_bits & 1
                    and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), "REGULAR_ZIP_MEMBER")
            total += info.file_size
            require(info.file_size <= 4 * MIB and total <= expanded_limit, "ZIP_EXPANSION_LIMIT")
            data = z.read(info)
            require(len(data) == info.file_size, "ZIP_COMPLETE_CRC_READ")
            members[name] = data
    return members

def npy_payload(raw, expected_shape, expected_dtype):
    require(type(raw) is bytes and raw[:6] == b"\x93NUMPY" and len(raw) >= 10, "NPY_MAGIC")
    version = tuple(raw[6:8])
    require(version in ((1, 0), (2, 0), (3, 0)), "NPY_VERSION")
    length_bytes = 2 if version == (1, 0) else 4
    hlen = int.from_bytes(raw[8:8 + length_bytes], "little")
    offset = 8 + length_bytes + hlen
    require(0 < hlen <= 16384 and offset <= len(raw) and offset % 16 == 0, "NPY_HEADER_LIMIT")
    text = raw[8 + length_bytes:offset]
    require(text.endswith(b"\n"), "NPY_HEADER_TERMINATION")
    tree = ast.parse(text.decode("utf8" if version == (3, 0) else "latin1").strip(), mode="eval").body
    require(type(tree) is ast.Dict, "LITERAL_NPY_HEADER")
    keys = [ast.literal_eval(k) for k in tree.keys]
    require(len(keys) == len(set(keys)) == 3 and set(keys) == {"descr", "fortran_order", "shape"},
            "EXACT_NPY_HEADER_KEYS")
    meta = ast.literal_eval(tree)
    require(meta["descr"] == expected_dtype and expected_dtype in ("<f4", "<f8")
            and meta["fortran_order"] is False and type(meta["shape"]) is tuple
            and meta["shape"] == expected_shape and all(type(v) is int and 0 < v <= 384 for v in meta["shape"]),
            "EXACT_NPY_DTYPE_SHAPE_ORDER")
    size = 1
    for v in expected_shape:
        size *= v
    width = 4 if expected_dtype == "<f4" else 8
    require(len(raw) - offset == size * width, "EXACT_NPY_PAYLOAD_LENGTH")
    count("npy_headers_checked")
    return raw[offset:]

def finite_words(payload, width, count_key):
    require(width in (32, 64) and len(payload) % (width // 8) == 0, "COMPLETE_IEEE_PAYLOAD")
    words = tuple(v[0] for v in struct.iter_unpack("<I" if width == 32 else "<Q", payload))
    values = tuple(decode_ieee_word(word, width) for word in words)
    count(count_key, len(values))
    return words, values

def training_json_lines(raw):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:
        expanded = f.read(4 * MIB + 1)
    require(len(expanded) <= 4 * MIB, "BOUNDED_TRAIN_GZIP")
    lines = expanded.splitlines()
    require(len(lines) == 384 and all(0 < len(x) <= 65536 for x in lines), "ORIGINAL_384_TRAIN_LINES")
    records = tuple(json_load(line) for line in lines)
    require(all(type(row) is dict and row.get("split") == "train" and type(row.get("row_id")) is int
                and "label" in row and "latent_evaluation_path" in row for row in records), "ORIGINAL_TRAIN_ROLE")
    require(len({r["row_id"] for r in records}) == 384, "UNIQUE_ORIGINAL_TRAIN_ID")
    count("mixed_TRAIN_JSON_rows_decoded", 384)
    count("mixed_label_fields_lexically_decoded_not_used", 384)
    count("mixed_latent_fields_lexically_decoded_not_used", 384)
    return records, len(expanded)
