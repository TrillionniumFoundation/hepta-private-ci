"""Admit complete prior-phase originals and restore all 22 checkpoint blocks."""
import hashlib
import json
from pathlib import Path
import numpy as np
import torch
import neural_media_model as neural
from stateful_phase_media import BODY_SHAPES, PublicProjection, StatefulPhaseMedia
from memory_parameters import snapshot


def admit_stage(root, manifest_sha256, phase, admission):
    root = Path(root)
    raw = (root/"FILE_MANIFEST.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest_sha256:
        raise ValueError("Explicit complete prior-phase manifest hash differs")
    manifest = json.loads(raw)
    for name, identity in manifest["files"].items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts or str(relative) != name:
            raise ValueError("Canonical prior-phase filename")
        content = (root/relative).read_bytes()
        if {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()} != identity:
            raise ValueError("Retained original changed: " + name)
    if ("COMPLETE.json" not in manifest["files"] or "ADMISSION.json" not in manifest["files"]
            or "FAILURE.json" in manifest["files"]):
        raise ValueError("A complete sealed prior phase, never a partial prefix")
    previous = json.loads((root/"ADMISSION.json").read_bytes())
    completion = json.loads((root/"COMPLETE.json").read_bytes())
    if previous.get("phase") != phase or completion.get("phase") != phase or completion.get("completed") is not True:
        raise ValueError("Declared predecessor phase did not complete")
    for key in ("freeze_commit", "source_manifest_sha256", "environment_lock_sha256", "environment",
                "physical_profile", "physical_signature"):
        if previous[key] != admission[key]:
            raise ValueError("Source/environment/physical identity changed between phases")
    return root, manifest, completion


def restore(root, candidate, identity, engine):
    stem = "anchor" if candidate in ("legacy_anchor", "memory_anchor") else candidate
    raw = (root/f"checkpoints/{stem}.words").read_bytes()
    layout = json.loads((root/f"checkpoints/{stem}.json").read_bytes())
    if (len(raw) != identity["bytes"] or hashlib.sha256(raw).hexdigest() != identity["sha256"]
            or layout["sha256"] != identity["sha256"] or layout["bytes"] != len(raw)):
        raise ValueError("Exact candidate parameter-word identity")
    expected = tuple(("base."+n, shape, torch.float32) for n, shape in neural.SHAPES)
    expected += tuple(("phase."+n, shape, torch.float64) for n, shape in BODY_SHAPES.items())
    expected += (("projection.weight", (44,), torch.float64), ("projection.bias", (), torch.float64))
    if len(layout["blocks"]) != 22 or len(expected) != 22:
        raise ValueError("Complete 22-block restored model")
    values, offset = {}, 0
    for row, (name, shape, dtype) in zip(layout["blocks"], expected):
        if (row["name"], tuple(row["shape"]), row["dtype"], row["offset"]) != (name, shape, str(dtype), offset):
            raise ValueError("Exact original candidate layout")
        count = int(np.prod(shape, dtype=np.int64))*(4 if dtype == torch.float32 else 8)
        part = raw[offset:offset+count]
        if row["bytes"] != count or hashlib.sha256(part).hexdigest() != row["sha256"]:
            raise ValueError("Full restored parameter block")
        value = torch.from_numpy(np.frombuffer(part, dtype="<f4" if dtype == torch.float32 else "<f8").copy().reshape(shape))
        if value.dtype != dtype or not bool(torch.isfinite(value).all()):
            raise ValueError("Finite restored CPU parameter words")
        values[name] = value.requires_grad_(True)
        offset += count
    if offset != len(raw):
        raise ValueError("No omitted or trailing restored parameter words")
    base = neural.NeuralMedia(static=False)
    with torch.no_grad():
        for name, _ in neural.SHAPES:
            base.weights[name].copy_(values["base."+name])
    body = {name: values["phase."+name] for name in BODY_SHAPES}
    projection = PublicProjection(values["projection.weight"], values["projection.bias"])
    model = StatefulPhaseMedia(base, engine)
    model._base()
    model._body(body)
    projection.check()
    if snapshot(model, body, projection)[0] != raw:
        raise ValueError("Restoring the complete model changed parameter words")
    return model, body, projection
