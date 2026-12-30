"""Bounded private tensor snapshots; freshness is enforced by the external owner.

A valid file digest proves byte identity only. Never invoke an adapter after a
snapshot load until BudgetOwner.restore has fenced the current frontier.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import struct

import torch

MAX_BYTES = 4 * 1024 * 1024
DTYPES = (torch.float32, torch.int64, torch.uint8)


def clone_tree(value, depth=0):
    if depth > 12:
        raise ValueError("state nesting bound")
    if isinstance(value, torch.Tensor):
        if value.device.type != "cpu" or value.dtype not in DTYPES or value.numel() > MAX_BYTES:
            raise ValueError("unsupported private tensor")
        if value.is_floating_point() and not bool(torch.isfinite(value).all()):
            raise ValueError("nonfinite private state")
        # clone, not a slice: torch.save otherwise serializes the backing storage.
        return value.detach().contiguous().clone()
    if value is None or type(value) in (str, int, bool):
        return value
    if isinstance(value, (tuple, list)):
        if len(value) > 256:
            raise ValueError("state sequence bound")
        values = [clone_tree(x, depth + 1) for x in value]
        return tuple(values) if isinstance(value, tuple) else values
    if isinstance(value, dict) and all(type(k) is str for k in value):
        if len(value) > 64:
            raise ValueError("state mapping bound")
        return {k: clone_tree(v, depth + 1) for k, v in value.items()}
    raise ValueError("unsupported private state value")


def tree_digest(value):
    """Type, shape, key and byte sensitive; no management epoch in the payload."""
    state = clone_tree(value)
    digest = hashlib.sha256()
    total = 0

    def field(tag, data):
        nonlocal total
        total += len(data)
        if total > MAX_BYTES:
            raise ValueError("private state byte bound")
        digest.update(tag + struct.pack("<Q", len(data)) + data)

    def visit(item):
        if isinstance(item, torch.Tensor):
            metadata = json.dumps([str(item.dtype), list(item.shape)], separators=(",", ":")).encode()
            field(b"T", metadata)
            field(b"B", item.numpy().tobytes(order="C"))
        elif isinstance(item, dict):
            field(b"D", str(len(item)).encode())
            for key in sorted(item):
                field(b"K", key.encode("utf-8"))
                visit(item[key])
        elif isinstance(item, (tuple, list)):
            field(b"L" if isinstance(item, list) else b"P", str(len(item)).encode())
            for child in item:
                visit(child)
        else:
            field(b"J", json.dumps(item, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))

    visit(state)
    return digest.hexdigest()


def tensor_storage_receipt(value):
    rows = []

    def visit(item, path):
        if isinstance(item, torch.Tensor):
            logical = item.numel() * item.element_size()
            rows.append(dict(path=path, shape=list(item.shape), dtype=str(item.dtype),
                             logical_bytes=logical, storage_bytes=item.untyped_storage().nbytes()))
        elif isinstance(item, dict):
            for key in sorted(item):
                visit(item[key], path + "/" + key)
        elif isinstance(item, (tuple, list)):
            for index, child in enumerate(item):
                visit(child, path + "/" + str(index))

    visit(value, "")
    return rows


def write_snapshot(path, payload, frontier, binding):
    """Create one new 0600 private file. The caller supplies a committed frontier."""
    copied = clone_tree(payload)
    if tree_digest(copied) != frontier["state_digest"]:
        raise ValueError("snapshot payload differs from the owner frontier")
    envelope = dict(schema="hepta.real-forward-private-snapshot.v1", payload=copied,
                    frontier=dict(frontier), binding=dict(binding))
    clone_tree(envelope)  # Reject unsupported non-tensor metadata before torch.save.
    buffer = io.BytesIO()
    torch.save(envelope, buffer)
    raw = buffer.getvalue()
    if len(raw) > MAX_BYTES:
        raise ValueError("serialized snapshot byte bound")
    path = Path(path)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as target:
        target.write(raw)
        target.flush()
        os.fsync(target.fileno())
    rows = tensor_storage_receipt(copied)
    if not all(row["logical_bytes"] == row["storage_bytes"] for row in rows):
        raise ValueError("snapshot retains hidden tensor backing storage")
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(), tensors=rows,
                payload_digest=tree_digest(copied), owner_freshness_proved_by_file=False)


def read_snapshot(path, expected_sha256):
    path = Path(path)
    if path.is_symlink() or not 0 < path.stat().st_size <= MAX_BYTES:
        raise ValueError("bounded regular private snapshot required")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("private snapshot file identity mismatch")
    value = torch.load(io.BytesIO(raw), weights_only=True, map_location="cpu")
    if (not isinstance(value, dict) or set(value) != {"schema", "payload", "frontier", "binding"}
            or value["schema"] != "hepta.real-forward-private-snapshot.v1"):
        raise ValueError("private snapshot envelope mismatch")
    value = clone_tree(value)
    if tree_digest(value["payload"]) != value["frontier"]["state_digest"]:
        raise ValueError("private snapshot state identity mismatch")
    return value
