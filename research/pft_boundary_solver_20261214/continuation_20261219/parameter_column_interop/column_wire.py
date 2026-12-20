"""Small bounded byte protocol; NumPy is imported only inside array helpers."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import stat


def need(value, reason):
    if not value:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode()


def parse(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "duplicate_json_key")
            result[key] = value
        return result

    def bad(_):
        raise ValueError("nonfinite_json_number")

    value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=bad)
    need(isinstance(value, dict), "json_object_required")
    return value


def safe(path):
    path = Path(path)
    need(path.is_absolute() and ".." not in path.parts, "absolute_clean_path_required")
    need(not any(p.is_symlink() for p in (path, *path.parents)), "symlink_path_refused")
    return path


def read(path, limit=1048576):
    path = safe(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= limit, "file_type_or_extent")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(limit + 1)
        after = os.fstat(fd)
        signature = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        need(signature(before) == signature(after) and len(raw) == before.st_size,
             "file_changed_during_read")
        return raw
    finally:
        os.close(fd)


def record(path, limit=1048576):
    raw = read(path, limit)
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def pinned(path, spec, limit=1048576):
    raw = read(path, limit)
    expected_bytes = spec.get("bytes", spec.get("file_bytes"))
    need(len(raw) == expected_bytes and sha(raw) == spec["sha256"], "pinned_file_mismatch")
    return raw


def fsync_directory(path):
    fd = os.open(safe(path), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_new(path, raw, limit=1048576):
    path = safe(path)
    need(isinstance(raw, bytes) and len(raw) <= limit, "new_file_extent")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    fsync_directory(path.parent)
    result = record(path, limit)
    need(result["sha256"] == sha(raw), "new_file_readback_mismatch")
    return result


def write_json(path, value):
    return write_new(path, canonical(value))


def read_json(path, limit=1048576):
    return parse(read(path, limit))


def encode(array):
    import numpy as np
    array = np.ascontiguousarray(array)
    need(array.dtype.str in ("<f8", "<f4", "<u4") and np.isfinite(array).all(),
         "array_dtype_or_finiteness")
    raw = array.tobytes(order="C")
    return {"dtype": array.dtype.str, "shape": list(array.shape), "bytes": len(raw),
            "sha256": sha(raw), "base64": base64.b64encode(raw).decode("ascii")}


def decode(value, shape, dtype):
    import numpy as np
    need(set(value) == {"dtype", "shape", "bytes", "sha256", "base64"}, "array_wire_fields")
    need(value["shape"] == list(shape) and value["dtype"] == dtype, "array_wire_schema")
    size = int(np.prod(shape)) * np.dtype(dtype).itemsize
    need(value["bytes"] == size and len(value["base64"]) == 4 * ((size + 2) // 3),
         "array_wire_extent")
    raw = base64.b64decode(value["base64"], validate=True)
    need(len(raw) == size and sha(raw) == value["sha256"], "array_wire_hash")
    array = np.frombuffer(raw, dtype=dtype).reshape(shape).copy()
    need(np.isfinite(array).all(), "nonfinite_array")
    return array


def write_npz(path, **arrays):
    import numpy as np
    stream = io.BytesIO()
    np.savez(stream, **arrays)
    return write_new(path, stream.getvalue())


def read_npz(path, spec, fields):
    import numpy as np
    raw = pinned(path, spec)
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        return {name: archive[name] for name in fields}


def response_identity(response, request, packet, source_sha):
    need(response.get("schema") == "pft.parameter-column.owner-response.v1"
         and response.get("complete") is True, "owner_response_not_complete")
    for key in ("run_id", "phase", "owner_id", "columns", "packet_sha256", "dual_sha256"):
        need(response.get(key) == request.get(key), "owner_response_" + key + "_mismatch")
    need(response.get("request_sha256") == sha(canonical(request))
         and response.get("packet_sha256") == sha(canonical(packet))
         and response.get("source_freeze_sha256") == source_sha, "owner_response_source_or_request")
    return response
