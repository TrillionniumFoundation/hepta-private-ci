"""Explicit numeric-memory adapter; parent large weights are never overwritten."""

from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np

from .compile_patch import digest, read_patch
from . import memory
from ..direct_stem_20261227.consumer import forward_checked, load_direct_stem


@dataclass(frozen=True)
class BoundState:
    """State belongs to one bank revision, scope, model and readout identity."""

    binding: tuple
    tensors: object
    now: int
    expires_at: int | None


def load_edited(model_directory, patch_directory):
    """Load the complete parent then assign the explicit CPU-created patch."""
    import torch

    arrays, patch = read_patch(patch_directory)
    parent_hash = digest((Path(model_directory) / "manifest.json").read_bytes())
    if parent_hash != patch["base_manifest_sha256"]:
        raise ValueError("patch belongs to a different parent")
    model, loaded = load_direct_stem(model_directory)
    head = model.heads["MEM"]
    for field, expected in (
        (head.weight, arrays["original_weight"]),
        (head.bias, arrays["original_bias"]),
    ):
        if not np.array_equal(field.detach().numpy(), expected):
            raise ValueError("actual parent head differs from the patch before-image")
    # Allocate ordinary tensors outside inference mode so Linear can inspect
    # their version counters on Torch backends that cache inference weights.
    readout = torch.nn.Linear(
        model.config.width, 32, bias=False, device="meta", dtype=torch.float32
    )
    readout.to_empty(device="cpu")
    with torch.inference_mode():
        head.weight.copy_(torch.from_numpy(arrays["weight"]))
        head.bias.copy_(torch.from_numpy(arrays["bias"]))
        readout.weight.copy_(torch.from_numpy(arrays["projection"]))
    readout.requires_grad_(False)
    model.memory_readout = readout
    model.requires_grad_(False)
    loaded["memory_patch"] = patch
    loaded["patch_manifest_sha256"] = digest(
        (Path(patch_directory) / "manifest.json").read_bytes()
    )
    return model, loaded


class MemoryStem:
    """Research consumer with exact lookup and an explicit new value32 event ABI."""

    def __init__(
        self,
        model,
        load_receipt,
        *,
        query_backend=None,
        backend_identity="python-exact-f32-v1",
    ):
        if not isinstance(backend_identity, str) or not backend_identity:
            raise ValueError("explicit query backend identity required")
        self.model = model
        self.query_backend = memory.query if query_backend is None else query_backend
        self.model_identity = (
            load_receipt["manifest_sha256"],
            load_receipt["patch_manifest_sha256"],
            backend_identity,
        )

    def consume(self, bank, keys, *, scope_id, now, source_frontiers, state=None):
        """Preflight an entire same-scope batch before any recurrent state advances."""
        import torch

        keys = np.asarray(keys)
        if (
            keys.dtype != np.float32
            or keys.ndim != 2
            or keys.shape[1] != 32
            or not 1 <= len(keys) <= 256
        ):
            raise ValueError("require 1..256 F32 keys of width 32")
        frontier_digest = digest(
            json.dumps(source_frontiers, sort_keys=True, allow_nan=False).encode()
        )
        binding = (
            *self.model_identity,
            bank.digest,
            bank.generation,
            scope_id,
            frontier_digest,
        )
        if state is not None and (
            not isinstance(state, BoundState) or state.binding != binding
        ):
            raise ValueError(
                "state belongs to a different bank/scope/model; explicit reset required"
            )
        if state is not None and (
            now < state.now
            or (state.expires_at is not None and now >= state.expires_at)
        ):
            raise ValueError(
                "state contains expired memory or time moved backward; reset required"
            )
        hits = [
            self.query_backend(
                bank,
                scope_id=scope_id,
                key32=k,
                now=now,
                source_frontiers=source_frontiers,
            )
            for k in keys
        ]
        if any(x["status"] != "Hit" for x in hits):
            return {
                "status": "Rejected",
                "lookups": hits,
                "state": state,
                "forward_calls": 0,
            }
        values = np.stack([x["value32"] for x in hits]).astype(np.float32)
        expiries = [
            hit["selected"]["expires_at"]
            for hit in hits
            if hit["selected"]["expires_at"] is not None
        ]
        if state is not None and state.expires_at is not None:
            expiries.append(state.expires_at)
        expires_at = min(expiries) if expiries else None
        device = next(self.model.parameters()).device
        inputs = torch.from_numpy(values[None]).to(device)
        result = forward_checked(
            self.model, inputs, None if state is None else state.tensors
        )
        with torch.inference_mode():
            decoded = self.model.memory_readout(result["hidden"])
        decoded = decoded[0].detach().cpu().numpy()
        if not np.isfinite(decoded).all() or np.any(np.abs(decoded) > 8.0):
            raise ValueError("decoded memory outside Cell Q24 representable contract")
        q24 = np.rint(decoded.astype(np.float64) * (1 << 24)).astype(np.int64)
        return {
            "status": "Hit",
            "lookups": hits,
            "exact_value32": values,
            "decoded_value32": decoded,
            "prediction_q24": q24,
            "drive_q24": np.rint(values.astype(np.float64) * (1 << 24)).astype(
                np.int64
            ),
            "MEM4": result["heads"]["MEM"][0].detach().cpu().numpy(),
            "state": BoundState(binding, result["state"], now, expires_at),
            "forward_calls": 1,
            "bank_digest": bank.digest,
            "bank_generation": bank.generation,
            "production_owner_admission": False,
        }
