"""Bounded standard-library I/O for the fixed same-capture source pipeline."""
import ast
import hashlib
import io
import json
import math
import os
from pathlib import Path
import struct
import zipfile

MAX_FILE = 4 * 1024 * 1024

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def digest(value):
    return sha(canonical(value))

def unique_pairs(items):
    value = {}
    for key, item in items:
        if key in value:
            raise ValueError("duplicate JSON key")
        value[key] = item
    return value

def decoded(raw):
    return json.loads(raw, object_pairs_hook=unique_pairs,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite JSON")))

def identity(raw):
    return dict(bytes=len(raw), sha256=sha(raw))

def read_exact(path, expected=None, maximum=MAX_FILE, observed=None):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular input required: " + str(path))
    before = path.stat()
    if not 0 < before.st_size <= maximum:
        raise ValueError("bounded nonempty input required")
    raw = path.read_bytes()
    after = path.stat()
    if (len(raw) != before.st_size or
            (before.st_ino, before.st_size, before.st_mtime_ns) !=
            (after.st_ino, after.st_size, after.st_mtime_ns)):
        raise ValueError("input changed during read")
    pin = identity(raw)
    if expected is not None and pin != expected:
        raise ValueError("fixed input identity differs: " + str(path))
    if observed is not None:
        if str(path) in observed and observed[str(path)] != pin:
            raise ValueError("input identity changed across reads")
        observed[str(path)] = pin
    return raw

def write_bytes(path, raw, maximum=MAX_FILE):
    if type(raw) is not bytes or not 0 <= len(raw) <= maximum:
        raise ValueError("bounded immutable output")
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise ValueError("output readback differs")
    return identity(raw)

def write_json(path, value, maximum=MAX_FILE):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    return write_bytes(path, raw, maximum)

def verify_after(observed):
    return {path: identity(read_exact(path, pin)) for path, pin in observed.items()}

def uint8_frames(npz, count, raw_sha256):
    """Read exactly the original numpy frames member, without importing NumPy."""
    expected_shape = (count, 24, 32, 32, 3)
    expected_bytes = math.prod(expected_shape)
    with zipfile.ZipFile(io.BytesIO(npz), "r") as archive:
        rows = archive.infolist()
        if len(rows) != 1 or rows[0].filename != "frames.npy":
            raise ValueError("one exact original frames.npy member")
        item = rows[0]
        if (item.is_dir() or item.flag_bits & 1 or item.compress_type not in (0, 8)
                or not expected_bytes < item.file_size <= expected_bytes + 4096):
            raise ValueError("bounded uint8 frame member")
        raw = archive.read(item)  # zipfile checks the complete member CRC.
    if raw[:6] != b"\x93NUMPY":
        raise ValueError("numpy source magic")
    version = tuple(raw[6:8])
    if version == (1, 0):
        header_size, offset = struct.unpack("<H", raw[8:10])[0], 10
    elif version == (2, 0):
        header_size, offset = struct.unpack("<I", raw[8:12])[0], 12
    else:
        raise ValueError("bounded original numpy format")
    if not 0 < header_size <= 4096 or offset + header_size > len(raw):
        raise ValueError("numpy header length")
    header_raw = raw[offset:offset + header_size]
    if not header_raw.endswith(b"\n"):
        raise ValueError("numpy header terminator")
    header = ast.literal_eval(header_raw.decode("latin1"))
    if (type(header) is not dict or set(header) != {"descr", "fortran_order", "shape"}
            or header["descr"] != "|u1" or header["fortran_order"] is not False
            or header["shape"] != expected_shape):
        raise ValueError("exact frozen uint8 C-order shape")
    data = raw[offset + header_size:]
    if len(data) != expected_bytes or sha(data) != raw_sha256:
        raise ValueError("all original frame bytes differ")
    return data

def verify_freeze(repo, freeze_path, expected_sha256):
    repo=Path(repo).resolve()
    raw=read_exact(freeze_path,maximum=65536)
    if sha(raw)!=expected_sha256:
        raise ValueError("external complete scientific source freeze")
    freeze=decoded(raw)
    if freeze["schema"]!="hepta.shared-capture-conditional-data-source.v1":
        raise ValueError("fixed data/trace/scorer source schema")
    rows=freeze["files"]
    if type(rows) is not list or not 1<=len(rows)<=64:
        raise ValueError("bounded complete source inventory")
    observed={}
    for row in rows:
        relative=Path(row["relative_path"])
        if relative.is_absolute() or ".." in relative.parts or str(relative)!=row["relative_path"]:
            raise ValueError("canonical frozen source location")
        source=repo/relative
        if str(source) in observed or not source.resolve().is_relative_to(repo):
            raise ValueError("unique in-repository frozen source")
        read_exact(source,{key:row[key] for key in ("bytes","sha256")},observed=observed)
    return identity(raw),observed
