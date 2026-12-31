"""Typed raw chunks v3: strict stored-NPZ envelope and type contracts."""
import ast
from dataclasses import dataclass
import hashlib
import json
import math
import re
import struct

SCHEMA = "hepta.hcsn.typed-chunks.v3"
FORMAT = "stored-npz-exact-envelope-v1"
DTYPES = {"<f4": (4, "<f"), "<f8": (8, "<d"), "|u1": (1, None)}
MAX_ARCHIVE_BYTES = 256 << 20
MAX_MANIFEST_BYTES = 8 << 20
MAX_CHUNK_BYTES = 1 << 20
MAX_ARRAYS = 10000
MAX_CHUNKS = 100000
MAX_HEADER_BYTES = 65536
MAX_PREFIX_BYTES = 131072
NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,119}")
DIGEST = re.compile(r"[0-9a-f]{64}")

class TypedChunkError(ValueError):
    """Invalid format, identity, typed range, or reader state."""

def need(value, message):
    if not value:
        raise TypedChunkError(message)

def integer(value, low, high, message):
    need(type(value) is int and low <= value <= high, message)
    return value

def keys(value, required, message):
    need(type(value) is dict and set(value) == set(required), message)
    return value

def sha(body):
    return hashlib.sha256(body).hexdigest()

def digest(value):
    need(type(value) is str and DIGEST.fullmatch(value) is not None, "SHA256 syntax")
    return value

def unique_pairs(pairs):
    answer = {}
    for key, value in pairs:
        need(key not in answer, "duplicate JSON key")
        answer[key] = value
    return answer

def reject_constant(_):
    raise TypedChunkError("nonfinite JSON constant")

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode()

def decode_hex(value, maximum):
    need(type(value) is str and len(value) <= 2 * maximum and
         re.fullmatch(r"(?:[0-9a-f]{2})*", value) is not None, "bounded lowercase hex")
    return bytes.fromhex(value)

def npy_header(body, *, header_only=False):
    need(type(body) is bytes and len(body) >= 10 and
         body[:8] == b"\x93NUMPY\x01\x00", "NPY v1 required")
    length = struct.unpack_from("<H", body, 8)[0]
    end = 10 + length
    need(0 < length <= MAX_HEADER_BYTES and end <= len(body), "NPY header length")
    try:
        text = body[10:end].decode("ascii")
        need(text.endswith("\n"), "NPY header newline")
        tree = ast.parse(text.strip(), mode="eval").body
        need(isinstance(tree, ast.Dict), "NPY header dictionary")
        labels = [ast.literal_eval(key) for key in tree.keys]
        need(len(labels) == 3 and set(labels) == {"descr", "fortran_order", "shape"},
             "NPY header keys")
        header = ast.literal_eval(tree)
    except (ValueError, TypeError, SyntaxError, UnicodeError) as exc:
        raise TypedChunkError("invalid NPY header") from exc
    need(type(header["descr"]) is str and header["descr"] in DTYPES, "supported dtype")
    need(type(header["fortran_order"]) is bool and not header["fortran_order"],
         "C-order required")
    shape = header["shape"]
    need(type(shape) is tuple and 1 <= len(shape) <= 8, "NPY shape rank")
    for dim in shape:
        integer(dim, 1, MAX_ARCHIVE_BYTES, "NPY shape dimension")
    count = math.prod(shape)
    width = DTYPES[header["descr"]][0]
    need(count * width <= MAX_ARCHIVE_BYTES, "array byte bound")
    need(len(body) == end if header_only else len(body) == end + count * width,
         "NPY payload extent")
    return header["descr"], shape, end

def check_payload(body, dtype):
    need(type(body) is bytes and dtype in DTYPES, "typed immutable payload")
    width, code = DTYPES[dtype]
    need(len(body) % width == 0, "unaligned typed payload")
    if code is not None:
        need(all(math.isfinite(value) for (value,) in struct.iter_unpack(code, body)),
             "nonfinite typed payload")

def local_prefix(prefix, name, npy_bytes):
    need(len(prefix) >= 30, "ZIP local header length")
    sig, version, flags, method, _, _, _, csize, usize, nlen, elen = struct.unpack_from(
        "<IHHHHHIIIHH", prefix)
    need(sig == 0x04034B50 and flags == 0 and method == 0, "stored ZIP local header")
    begin = 30 + nlen + elen
    need(0 < nlen <= 124 and begin < len(prefix), "ZIP local name/extra extent")
    need(prefix[30:30+nlen] == (name + ".npy").encode("ascii"), "ZIP member name")
    extra = prefix[30+nlen:begin]
    if csize == usize == 0xFFFFFFFF:
        need(version >= 45 and extra == struct.pack("<HHQQ", 1, 16, npy_bytes, npy_bytes),
             "ZIP64 local sizes")
    else:
        need(csize == usize == npy_bytes and not extra, "stored ZIP local sizes")
    dtype, shape, header_bytes = npy_header(prefix[begin:], header_only=True)
    return dtype, shape, prefix[begin:], header_bytes

@dataclass(frozen=True)
class Chunk:
    offset: int
    count: int
    bytes: int
    sha256: str

@dataclass(frozen=True)
class Array:
    name: str
    dtype: str
    shape: tuple
    prefix: bytes
    npy_header: bytes
    payload_bytes: int
    payload_sha256: str
    npy_sha256: str
    chunks: tuple

    @property
    def numel(self):
        return self.payload_bytes // DTYPES[self.dtype][0]

@dataclass(frozen=True)
class Layout:
    manifest_sha256: str
    npz_sha256: str
    npz_bytes: int
    max_chunk_bytes: int
    arrays: tuple
    tail: bytes

def load_manifest(body, *, expected_manifest_sha256, expected_npz_sha256):
    need(type(body) is bytes and 0 < len(body) <= MAX_MANIFEST_BYTES, "manifest bytes")
    digest(expected_manifest_sha256)
    digest(expected_npz_sha256)
    need(sha(body) == expected_manifest_sha256, "manifest identity mismatch")
    try:
        m = json.loads(body, object_pairs_hook=unique_pairs, parse_constant=reject_constant)
    except (ValueError, UnicodeError, TypeError) as exc:
        raise TypedChunkError("invalid manifest JSON") from exc
    keys(m, {"schema", "format", "source", "max_chunk_bytes", "arrays", "tail_hex"},
         "manifest fields")
    need(m["schema"] == SCHEMA and m["format"] == FORMAT, "typed v3 format")
    source = keys(m["source"], {"bytes", "sha256"}, "source fields")
    size = integer(source["bytes"], 1, MAX_ARCHIVE_BYTES, "archive size")
    need(digest(source["sha256"]) == expected_npz_sha256, "NPZ identity mismatch")
    cap = integer(m["max_chunk_bytes"], 8, MAX_CHUNK_BYTES, "chunk byte cap")
    need(type(m["arrays"]) is list and 1 <= len(m["arrays"]) <= MAX_ARRAYS,
         "array count")
    seen, arrays, chunk_total, archive_bytes = set(), [], 0, 0
    for record in m["arrays"]:
        keys(record, {"name", "dtype", "shape", "prefix_hex", "payload_bytes",
                      "payload_sha256", "npy_sha256", "chunks"}, "array fields")
        name = record["name"]
        need(type(name) is str and NAME.fullmatch(name) is not None and name not in seen,
             "unique array name")
        seen.add(name)
        dtype = record["dtype"]
        need(type(dtype) is str and dtype in DTYPES, "array dtype")
        need((name == "metadata" and dtype == "|u1") or
             (name != "metadata" and dtype in ("<f4", "<f8")), "array role/type")
        shape = record["shape"]
        need(type(shape) is list and 1 <= len(shape) <= 8, "array shape")
        for dim in shape:
            integer(dim, 1, MAX_ARCHIVE_BYTES, "shape dimension")
        width = DTYPES[dtype][0]
        count = math.prod(shape)
        nbytes = integer(record["payload_bytes"], 1, MAX_ARCHIVE_BYTES, "array bytes")
        need(count * width == nbytes, "shape/dtype extent")
        if name == "metadata":
            need(len(shape) == 1, "metadata vector")
        prefix = decode_hex(record["prefix_hex"], MAX_PREFIX_BYTES)
        need(len(prefix) >= 30, "ZIP/NPY prefix")
        nlen, elen = struct.unpack_from("<HH", prefix, 26)
        header_length = len(prefix) - 30 - nlen - elen
        need(0 < header_length <= MAX_HEADER_BYTES + 10, "NPY prefix extent")
        hdtype, hshape, header, _ = local_prefix(prefix, name, header_length + nbytes)
        need(hdtype == dtype and hshape == tuple(shape), "typed NPY header mismatch")
        need(type(record["chunks"]) is list and bool(record["chunks"]), "chunk list")
        offset, chunks = 0, []
        for item in record["chunks"]:
            keys(item, {"offset", "count", "bytes", "sha256"}, "chunk fields")
            need(integer(item["offset"], 0, count, "chunk offset") == offset, "chunk coverage")
            amount = integer(item["count"], 1, count, "chunk count")
            body_bytes = integer(item["bytes"], 1, cap, "chunk body bound")
            need(body_bytes == amount * width and offset + amount <= count,
                 "typed chunk extent")
            chunks.append(Chunk(offset, amount, body_bytes, digest(item["sha256"])))
            offset += amount
            chunk_total += 1
            need(chunk_total <= MAX_CHUNKS, "total chunk count")
        need(offset == count, "complete array coverage")
        arrays.append(Array(name, dtype, tuple(shape), prefix, header, nbytes,
                            digest(record["payload_sha256"]), digest(record["npy_sha256"]),
                            tuple(chunks)))
        archive_bytes += len(prefix) + nbytes
    need("metadata" in seen, "metadata member required")
    tail = decode_hex(m["tail_hex"], MAX_MANIFEST_BYTES)
    need(tail.startswith(b"PK\x01\x02") and len(tail) >= 22 and
         tail[-22:-18] == b"PK\x05\x06" and tail[-2:] == b"\x00\x00",
         "stored ZIP central directory and empty comment")
    need(archive_bytes + len(tail) == size, "complete archive extent")
    return Layout(expected_manifest_sha256, expected_npz_sha256, size, cap,
                  tuple(arrays), tail)
