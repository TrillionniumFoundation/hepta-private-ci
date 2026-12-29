"""Versioned compact eight-image serialization; no model or training operations."""
import hashlib
import io
import json
from pathlib import Path

import torch

KEYS = ("test_original_pixels", "normal", "zero_state", "swapped_state")
SHAPE = (8, 28, 28)
TENSOR_BYTES = 8 * 28 * 28 * 4
FREEZE = "research/cell_system_review_20261229/image_artifact_v2/SOURCE_FREEZE.json"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def verify_sources(repo, expected_sha256):
    repo = Path(repo).resolve()
    raw = (repo / FREEZE).read_bytes()
    if sha(raw) != expected_sha256:
        raise ValueError("V2 source-freeze identity mismatch")
    spec = json.loads(raw)
    if spec["schema"] != "hepta.image-artifact-source-freeze.v2":
        raise ValueError("unsupported V2 source freeze")
    for name, expected in spec["files"].items():
        path = (repo / name).resolve()
        if not path.is_relative_to(repo) or sha(path.read_bytes()) != expected:
            raise ValueError("V2 source mismatch: " + name)
    return expected_sha256


def validate_snapshot(value, compact=False):
    if type(value) is not dict or set(value) != set(KEYS):
        raise ValueError("exact four-field reconstruction snapshot required")
    for name in KEYS:
        item = value[name]
        if (type(item) is not torch.Tensor or item.device.type != "cpu"
                or item.layout != torch.strided or item.dtype != torch.float32
                or tuple(item.shape) != SHAPE or not bool(torch.isfinite(item).all())):
            raise ValueError("finite CPU float32 [8,28,28] required: " + name)
        if compact and (item.storage_offset() != 0 or not item.is_contiguous()
                        or item.untyped_storage().nbytes() != TENSOR_BYTES):
            raise ValueError("snapshot retains excess or noncontiguous storage: " + name)
    if compact and len({x.untyped_storage().data_ptr() for x in value.values()}) != 4:
        raise ValueError("snapshot fields must own independent storage")
    return value


def load_snapshot(source, compact=True):
    return validate_snapshot(torch.load(source, map_location="cpu", weights_only=True), compact)


def tensor_bytes(value):
    return value.detach().contiguous().numpy().tobytes()


def snapshot_bytes(value):
    validate_snapshot(value)
    # contiguous() alone can return the original already-contiguous [:8] view.
    owned = {name: value[name].detach().clone(memory_format=torch.contiguous_format)
             for name in KEYS}
    validate_snapshot(owned, compact=True)
    stream = io.BytesIO()
    torch.save(owned, stream)
    raw = stream.getvalue()
    loaded = load_snapshot(io.BytesIO(raw))
    if any(tensor_bytes(loaded[name]) != tensor_bytes(value[name]) for name in KEYS):
        raise ValueError("snapshot serialization changed tensor values")
    return raw


def save_reconstructions(path, value):
    raw = snapshot_bytes(value)
    path = Path(path)
    with path.open("xb") as output:
        output.write(raw)
    return dict(file=path.name, bytes=len(raw), sha256=sha(raw))
