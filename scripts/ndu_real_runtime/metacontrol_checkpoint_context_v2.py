"""Strict v2 context admission around the shared bounded checkpoint validator."""

from . import metacontrol_checkpoint as _checkpoint
from .critic_context import CriticContext, context_digest, require_context
from .metacontrol_context_v2 import MetacontrolHeads


def save_heads(candidate, path, *, context=None):
    candidate._require_context(context)
    return _checkpoint.save_heads(candidate, path)


def load_heads(raw, expected_sha256, *, context=None):
    """Validate original bytes once, then share all numeric and support checks."""
    data = _checkpoint._read_snapshot(raw, expected_sha256)
    require_context(context)
    bound_context = CriticContext.from_wire(
        data.get("context") if isinstance(data, dict) else None
    )
    require_context(context, bound_context)
    if not isinstance(data, dict) or set(data) != {
        "context",
        "critic_context_sha256",
        "receipt",
        "value",
        "identity",
        "effect",
        "mean",
        "scale",
        "minimum",
        "maximum",
        "shape",
        "supported_actions",
        "training_groups",
        "calibration_groups",
        "calibration",
    }:
        raise ValueError("Unknown checkpoint schema")
    pin = context_digest(bound_context)
    if data["critic_context_sha256"] != pin:
        raise ValueError("Checkpoint critic context digest differs")
    receipt = data["receipt"]
    if (
        not isinstance(receipt, dict)
        or receipt.get("schema") != "ndu.real.metacontrol-fit.v2"
        or receipt.get("critic_context_sha256") != pin
    ):
        raise ValueError("Training receipt/profile differs")
    projected = {
        key: value
        for key, value in data.items()
        if key not in {"context", "critic_context_sha256"}
    }
    projected["receipt"] = {
        key: value for key, value in receipt.items() if key != "critic_context_sha256"
    }
    projected["receipt"]["schema"] = "ndu.real.metacontrol-fit.v1"
    calibration = data["calibration"]
    if calibration is not None:
        if not isinstance(calibration, dict):
            raise ValueError("Invalid calibration schema")
        if calibration.get("critic_context_sha256") != pin:
            raise ValueError("Invalid frozen calibration")
        projected["calibration"] = {
            key: value
            for key, value in calibration.items()
            if key != "critic_context_sha256"
        }
    numeric = _checkpoint._load_snapshot(projected)
    candidate = MetacontrolHeads()
    candidate.__dict__ = numeric.__dict__
    candidate._context = bound_context
    candidate.receipt = receipt
    if candidate.calibration is not None:
        candidate.calibration["critic_context_sha256"] = pin
    candidate._require_context(context)
    return candidate
