"""Bounded complete-byte inputs and create-only research-clone records."""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import zipfile


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(raw):
    return dict(bytes=len(raw), sha256=digest(raw))


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def parsed(raw):
    def unique(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    def invalid(value):
        raise ValueError("nonfinite JSON constant: " + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def read(path, expected, cap):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular original file required")
    with path.open("rb") as stream:
        raw = stream.read(cap + 1)
    if len(raw) > cap or pin(raw) != expected:
        raise ValueError("complete original input bytes differ")
    return raw


def gunzip_json(raw, cap=16 << 20):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        decoded = stream.read(cap + 1)
    if len(decoded) > cap:
        raise ValueError("decompressed JSON cap")
    return parsed(decoded)


def archive(raw, count, total_cap):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        if (len(infos) != count or len({x.filename for x in infos}) != count
                or any(x.is_dir() or x.flag_bits & 1 or x.file_size > 16 << 20
                       or Path(x.filename).is_absolute() or ".." in Path(x.filename).parts
                       for x in infos)
                or sum(x.file_size for x in infos) > total_cap):
            raise ValueError("bounded unique complete archive")
        return {x.filename: z.read(x) for x in infos}


def owner_archive(raw):
    members = archive(raw, 70, 16 << 20)
    manifest = parsed(members["ARTIFACT_MEMBERS.json"])
    if set(members) != set(manifest) | {"ARTIFACT_MEMBERS.json"}:
        raise ValueError("complete original owner manifest")
    for name, expected in manifest.items():
        if pin(members[name]) != expected:
            raise ValueError("original owner member SHA")
    return members


def put(directory, name, raw, per_file=4 << 20, total=24 << 20):
    directory = Path(directory)
    if Path(name).name != name or len(raw) > per_file:
        raise ValueError("bounded flat output")
    paths = list(directory.iterdir())
    if (len(paths) >= 180 or any(x.is_symlink() or not x.is_file() for x in paths)
            or sum(x.stat().st_size for x in paths) + len(raw) > total):
        raise ValueError("complete output capacity")
    path = directory / name
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    if path.read_bytes() != raw:
        raise ValueError("whole output readback")
    return pin(raw)


def save_json(directory, name, value):
    return put(directory, name, encoded(value))


def save_arrays(directory, name, **arrays):
    import numpy as np
    buffer = io.BytesIO()
    np.savez_compressed(buffer, **arrays)
    return put(directory, name, buffer.getvalue())


def original_world_arrays(raw, expected_rows):
    import numpy as np
    members = archive(raw, 8, 8 << 20)
    wanted = {x + ".npy" for x in
              ("raw_q", "aligned_q", "scores", "actions", "terminal_winners", "matrix", "inner", "outer")}
    if set(members) != wanted:
        raise ValueError("complete original reconstruction array layout")
    # All eight members have been read for CRC; only three are semantically decoded.
    result = {}
    for name, dtype, shape in (("scores", "<f8", (expected_rows, 6)),
                               ("actions", "i1", (expected_rows,)),
                               ("terminal_winners", "i1", (expected_rows,))):
        value = np.load(io.BytesIO(members[name + ".npy"]), allow_pickle=False)
        if value.dtype != np.dtype(dtype) or value.shape != shape or not np.isfinite(value).all():
            raise ValueError("original score/action dtype, shape or finite gate")
        result[name] = value
    return result
