"""Bounded source and frozen-array identities for the standalone qualification."""
import os
for _key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_key] = "1"
import hashlib
import io
import json
from pathlib import Path
import numpy as np


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def checked_bytes(pin, maximum=16 * 1024 * 1024):
    path = Path(pin["path"])
    assert path.stat().st_size <= maximum
    raw = path.read_bytes()
    assert digest(raw) == pin["sha256"]
    if "bytes" in pin:
        assert len(raw) == pin["bytes"]
    return raw


def checked_json(pin):
    return json.loads(checked_bytes(pin))


def array(pin):
    value = np.load(io.BytesIO(checked_bytes(pin)), allow_pickle=False)
    payload = pin["payload"]
    assert value.shape == tuple(payload["shape"]) and value.dtype.str == payload["dtype_str"]
    assert value.nbytes == payload["bytes"] and digest(value.tobytes(order="C")) == payload["sha256"]
    assert np.isfinite(value).all()
    return value


def archive(pin):
    return np.load(io.BytesIO(checked_bytes(pin)), allow_pickle=False)


def publish(path, value, binary=False):
    raw = value if binary else (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": str(path), "bytes": len(raw), "sha256": digest(raw)}


def plan(root, expected):
    raw = (root / "PLAN.json").read_bytes()
    assert digest(raw) == expected
    value = json.loads(raw)
    for name, checksum in value["source_sha256"].items():
        assert digest((root / name).read_bytes()) == checksum
    assert value["dual_denominator"] == 1 << 52 and value["fractional_bits"] == 128
    assert value["series_terms"] == 64 and value["head_count"] == 12
    return value
