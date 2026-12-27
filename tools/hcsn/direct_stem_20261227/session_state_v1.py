"""Versioned local recurrent-state snapshots; no owner/fencing authority."""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import tempfile
import zipfile

import numpy as np

SCHEMA = "hepta.hcsn.direct-stem.local-session.v1"
MAX_SCALARS = 8_000_000
MAX_FILE_BYTES = 64 * 1024 * 1024 + 65536
BINDING_KEYS = {
    "base_manifest_sha256", "consumer_source_sha256", "head_edit",
    "encoder_id", "preprocess_id", "projection_id", "generation",
    "session_id", "state_shape", "numerical_profile",
}
PROFILE_TEXT = {"python", "numpy", "torch", "device", "device_name",
                "dtype", "scan_mode", "matmul_precision"}
PROFILE_FLAGS = {"allow_tf32", "mkldnn_enabled", "deterministic_algorithms"}
PROFILE_INTS = {"torch_num_threads", "torch_num_interop_threads"}


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _hex(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def _text(value):
    return type(value) is str and 0 < len(value) <= 160 and value.isprintable()


def validate_binding(binding):
    if type(binding) is not dict or set(binding) != BINDING_KEYS:
        raise ValueError("session binding fields")
    for key in ("base_manifest_sha256", "consumer_source_sha256"):
        if not _hex(binding[key]):
            raise ValueError("session source identity")
    for key in ("encoder_id", "preprocess_id", "projection_id", "session_id"):
        if not _text(binding[key]):
            raise ValueError("session contract identifier")
    if type(binding["generation"]) is not int or not 0 <= binding["generation"] < 2**63:
        raise ValueError("session generation")
    shape = binding["state_shape"]
    if (type(shape) is not list or len(shape) != 3 or
            any(type(x) is not int or x < 1 for x in shape) or
            math.prod(shape) > MAX_SCALARS):
        raise ValueError("session state shape")
    head = binding["head_edit"]
    if head is not None and (type(head) is not dict or
            set(head) != {"manifest_sha256", "arrays_sha256"} or
            not all(_hex(value) for value in head.values())):
        raise ValueError("session head edit identity")
    profile = binding["numerical_profile"]
    if type(profile) is not dict or set(profile) != PROFILE_TEXT | PROFILE_FLAGS | PROFILE_INTS:
        raise ValueError("session numerical profile fields")
    if (not all(_text(profile[key]) for key in PROFILE_TEXT) or
            not all(type(profile[key]) is bool for key in PROFILE_FLAGS) or
            not all(type(profile[key]) is int and 1 <= profile[key] <= 4096
                    for key in PROFILE_INTS) or profile["dtype"] != "float32" or
            profile["scan_mode"] not in ("sequential", "parallel")):
        raise ValueError("session numerical profile values")
    return binding


def numerical_profile(model, scan_mode="sequential"):
    import platform
    import torch

    parameter = next(model.parameters())
    device = parameter.device
    return {
        "python": platform.python_version(), "numpy": np.__version__,
        "torch": str(torch.__version__), "device": str(device),
        "device_name": (torch.cuda.get_device_name(device) if device.type == "cuda"
                        else platform.machine() + ":cpu"),
        "dtype": str(parameter.dtype).removeprefix("torch."),
        "scan_mode": scan_mode, "matmul_precision": torch.get_float32_matmul_precision(),
        "allow_tf32": bool(torch.backends.cuda.matmul.allow_tf32),
        "mkldnn_enabled": bool(torch.backends.mkldnn.enabled),
        "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
        "torch_num_threads": torch.get_num_threads(),
        "torch_num_interop_threads": torch.get_num_interop_threads(),
    }


def _position(value):
    if type(value) is not int or not 0 <= value < 2**63:
        raise ValueError("next event index")
    return value


def _state(value, shape):
    if (not isinstance(value, np.ndarray) or value.dtype != np.dtype("<f4") or
            tuple(value.shape) != tuple(shape) or not np.isfinite(value).all() or
            not ((value >= 0) & (value <= 1)).all()):
        raise ValueError("state must be exact F32 shape, finite and in [0,1]")
    return value.copy(order="C")


def save_snapshot(path, b, ready, *, next_event_index, binding):
    """Atomically publish a new file, preserving every existing snapshot."""
    validate_binding(binding)
    position = _position(next_event_index)
    b, ready = (_state(value, binding["state_shape"]) for value in (b, ready))
    metadata = dict(schema=SCHEMA, binding=binding, next_event_index=position,
                    b_sha256=_sha(b.tobytes()), ready_sha256=_sha(ready.tobytes()))
    encoded = json.dumps(metadata, sort_keys=True, separators=(",", ":"),
                         allow_nan=False).encode("utf-8")
    if len(encoded) > 16384:
        raise ValueError("session metadata too large")
    target = Path(path)
    descriptor, temporary = tempfile.mkstemp(prefix=".session-", dir=target.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            np.savez(stream, b=b, ready=ready, metadata=np.frombuffer(encoded, dtype=np.uint8))
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, target, follow_symlinks=False)
        os.unlink(temporary)
        parent_fd = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(parent_fd)
        finally:
            os.close(parent_fd)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return load_snapshot(target, expected_binding=binding,
                         expected_next_event_index=position)[2]


def _member(archive, name, expected_shape, dtype):
    info = archive.getinfo(name)
    if info.compress_type != zipfile.ZIP_STORED or info.file_size > MAX_FILE_BYTES:
        raise ValueError("snapshot member encoding/size")
    with archive.open(info) as stream:
        if np.lib.format.read_magic(stream) != (1, 0):
            raise ValueError("snapshot NPY version")
        shape, fortran, actual_dtype = np.lib.format.read_array_header_1_0(
            stream, max_header_size=2048)
        if (fortran or actual_dtype != np.dtype(dtype) or
                (expected_shape is not None and shape != tuple(expected_shape))):
            raise ValueError("snapshot member shape/dtype")
        if expected_shape is None and (len(shape) != 1 or not 1 <= shape[0] <= 16384):
            raise ValueError("snapshot metadata shape")
        size = math.prod(shape) * actual_dtype.itemsize
        raw = stream.read(size + 1)
        if len(raw) != size:
            raise ValueError("snapshot member truncated or has trailing bytes")
        return np.frombuffer(raw, dtype=actual_dtype).reshape(shape).copy()


def load_snapshot(path, *, expected_binding, expected_next_event_index):
    """Return independent NumPy arrays and a receipt after strict admission."""
    validate_binding(expected_binding)
    _position(expected_next_event_index)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or
                before.st_size > MAX_FILE_BYTES):
            raise ValueError("snapshot must be a bounded, single-link regular file")
        with zipfile.ZipFile(stream) as archive:
            names = [entry.filename for entry in archive.infolist()]
            if sorted(names) != ["b.npy", "metadata.npy", "ready.npy"]:
                raise ValueError("snapshot members missing, duplicated or unknown")
            encoded = _member(archive, "metadata.npy", None, np.uint8).tobytes()
            metadata = json.loads(encoded.decode("utf-8"), object_pairs_hook=_unique)
            if (type(metadata) is not dict or set(metadata) !=
                    {"schema", "binding", "next_event_index", "b_sha256", "ready_sha256"} or
                    metadata["schema"] != SCHEMA):
                raise ValueError("snapshot metadata schema")
            validate_binding(metadata["binding"])
            _position(metadata["next_event_index"])
            if (metadata["binding"] != expected_binding or
                    metadata["next_event_index"] != expected_next_event_index):
                raise ValueError("snapshot model/head/profile/generation/cursor identity mismatch")
            values = []
            for name in ("b", "ready"):
                value = _member(archive, name + ".npy", expected_binding["state_shape"], "<f4")
                value = _state(value, expected_binding["state_shape"])
                if not _hex(metadata[name + "_sha256"]) or _sha(value.tobytes()) != metadata[name + "_sha256"]:
                    raise ValueError("snapshot state integrity")
                values.append(value)
        stream.seek(0)
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
        after = os.fstat(stream.fileno())
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise ValueError("snapshot changed during admission")
    receipt = dict(schema=SCHEMA, snapshot_sha256=digest.hexdigest(),
                   bytes=before.st_size, next_event_index=metadata["next_event_index"],
                   binding=metadata["binding"], scope="research-local continuation; no owner authority")
    return values[0], values[1], receipt

