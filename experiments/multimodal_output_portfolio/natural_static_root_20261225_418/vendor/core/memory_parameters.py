"""Word-preserving head8 construction and independent bounded proposals."""
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import torch
import neural_media_model as neural
from stateful_phase_media import StatefulPhaseMedia, PublicProjection, BODY_SHAPES, zero_drive_initialization

HEAD_SHA = "90fab334794c9dbfae2b1eaf8d64fd97497cd14ca6c615a53686ac18d24b6654"
LAYOUT_SHA = "4fc62b34f96f6ebe23bb8e516ec91fd0d2e81177e056a0c987ed1a3e63a3e3d0"


def words(value):
    return value.detach().contiguous().numpy().tobytes(order="C")


def full_parameters(model, body, projection):
    return (tuple(("base."+name, model.base.weights[name]) for name, _ in neural.SHAPES)
            + tuple(("phase."+name, body[name]) for name in BODY_SHAPES)
            + (("projection.weight", projection.weight), ("projection.bias", projection.bias)))


def snapshot(model, body, projection):
    raw, layout, offset = [], [], 0
    for name, value in full_parameters(model, body, projection):
        part = words(value)
        layout.append({"name": name, "shape": list(value.shape), "dtype": str(value.dtype),
                       "offset": offset, "bytes": len(part), "sha256": hashlib.sha256(part).hexdigest()})
        raw.append(part)
        offset += len(part)
    blob = b"".join(raw)
    return blob, {"blocks": layout, "bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest()}


def anchor(head_path, layout_path, engine):
    """No target/bank dependency and no random initializer."""
    raw, layout_raw = Path(head_path).read_bytes(), Path(layout_path).read_bytes()
    if len(raw) != 3308588 or hashlib.sha256(raw).hexdigest() != HEAD_SHA:
        raise ValueError("Exact previously selected head8 words required")
    if hashlib.sha256(layout_raw).hexdigest() != LAYOUT_SHA:
        raise ValueError("Exact original checkpoint layout required")
    layout = json.loads(layout_raw)
    expected = tuple(("base."+n, s) for n, s in neural.SHAPES)
    expected += tuple(("phase."+n, BODY_SHAPES[n]) for n in ("bias_0", "U_1", "bias_1"))
    if len(layout["layout"]) != len(expected) or layout["sha256"] != HEAD_SHA:
        raise ValueError("Complete 19-block original checkpoint")
    parts, offset = {}, 0
    for row, (name, shape) in zip(layout["layout"], expected):
        count = 4*math.prod(shape)
        if (row["name"], tuple(row["shape"]), row["offset"], row["bytes"]) != (name, shape, offset, count):
            raise ValueError("Original contiguous parameter layout differs")
        part = raw[offset:offset+count]
        value = torch.from_numpy(np.frombuffer(part, dtype="<f4").copy().reshape(shape))
        if not bool(torch.isfinite(value).all()) or words(value) != part:
            raise ValueError("Exact finite original parameter words")
        parts[name] = value
        offset += count
    if offset != len(raw):
        raise ValueError("No omitted original parameter bytes")
    base = neural.NeuralMedia(static=False)
    with torch.no_grad():
        for name, _ in neural.SHAPES:
            base.weights[name].copy_(parts["base."+name])
    body24 = {name: parts["phase."+name].to(torch.float64).clone().requires_grad_(True)
              for name in ("bias_0", "U_1", "bias_1")}
    body, projection = zero_drive_initialization(body24, new_requires_grad=True)
    result = StatefulPhaseMedia(base, engine)
    result._base()
    result._body(body)
    return result, body, projection


def proposal(anchor_model, anchor_body, anchor_projection, gradients, step):
    """Clone all 22 blocks, update only the 18 active blocks, never mutate anchor."""
    active = anchor_model.named_optimizer_tensors(anchor_body, anchor_projection)
    if tuple(name for name, _ in active) != tuple(name for name, _ in gradients):
        raise ValueError("Complete ordered active gradient")
    if step not in (1/8, 1/32, 1/128):
        raise ValueError("Only the prospectively fixed step grid")
    for (_, parameter), (_, gradient) in zip(active, gradients):
        if gradient.shape != parameter.shape or gradient.dtype != parameter.dtype or not bool(torch.isfinite(gradient).all()):
            raise ValueError("Finite full gradient with original dtype and shape")
    norm = math.sqrt(sum(float(g.to(torch.float64).square().sum()) for _, g in gradients))
    scale = step/max(1., norm)
    changed = {}
    with torch.no_grad():
        for name, value in full_parameters(anchor_model, anchor_body, anchor_projection):
            changed[name] = value.detach().clone()
        for name, gradient in gradients:
            bound = 1. if name.startswith("phase.U_") or name == "projection.weight" else 4.
            changed[name] = (changed[name]-scale*gradient).clamp(-bound, bound)
    base = neural.NeuralMedia(static=False)
    with torch.no_grad():
        for name, _ in neural.SHAPES:
            base.weights[name].copy_(changed["base."+name])
    body = {name: changed["phase."+name].requires_grad_(True) for name in BODY_SHAPES}
    projection = PublicProjection(changed["projection.weight"].requires_grad_(True),
                                  changed["projection.bias"].requires_grad_(True))
    model = StatefulPhaseMedia(base, anchor_model.engine)
    model._base()
    model._body(body)
    projection.check()
    return (model, body, projection), {"gradient_l2": norm, "step": step, "scale": scale}
