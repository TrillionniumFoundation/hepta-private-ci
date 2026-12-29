"""Actual shared Torch encoder; no module construction at import."""
import math
import struct
import torch
from .config import (ALPHA_L_MIN, ALPHA_L_SPAN, LENGTH,
                     PARAMETER_NAMES, PARAMETER_SHAPES, PARAMETER_SIZES)


class SharedEncoder(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.trunk = torch.nn.Linear(3, 6, dtype=torch.float64, device="cpu")
        self.z_head = torch.nn.Linear(6, 4, dtype=torch.float64, device="cpu")
        self.alpha_head = torch.nn.Linear(6, 4, dtype=torch.float64, device="cpu")

    def forward(self, observed):
        if (observed.dtype != torch.float64 or observed.device.type != "cpu"
                or observed.ndim != 2 or tuple(observed.shape)[1:] != (3,)):
            raise ValueError("CPU float64 public-observation matrix required")
        if not torch.isfinite(observed).all().item():
            raise ValueError("finite public observations required")
        hidden = torch.tanh(self.trunk(observed))
        z = (LENGTH-1.0)*torch.sigmoid(self.z_head(hidden))
        alpha = (ALPHA_L_MIN+ALPHA_L_SPAN*torch.sigmoid(self.alpha_head(hidden)))/LENGTH
        return z, alpha


def parameters(model):
    rows = list(model.named_parameters())
    if tuple(name for name, _ in rows) != PARAMETER_NAMES:
        raise ValueError("fixed parameter names/order required")
    for (_, parameter), shape in zip(rows, PARAMETER_SHAPES):
        if (tuple(parameter.shape) != shape or parameter.dtype != torch.float64
                or parameter.device.type != "cpu"):
            raise ValueError("parameter ABI changed")
    return rows


def values(model):
    out = [float(x) for _, p in parameters(model) for x in p.detach().reshape(-1).tolist()]
    if len(out) != 80 or not all(math.isfinite(x) for x in out):
        error = ArithmeticError("finite complete eighty-coordinate parameters required")
        error.diagnostics = {"parameter_values_returned": out}
        raise error
    return out


def raw_parameters(model):
    return struct.pack("<80d", *values(model))


def assign_values(model, flat):
    if len(flat) != 80 or not all(math.isfinite(x) for x in flat):
        raise ValueError("finite complete parameter assignment required")
    offset = 0
    with torch.no_grad():
        for (_, parameter), count, shape in zip(parameters(model), PARAMETER_SIZES, PARAMETER_SHAPES):
            parameter.copy_(torch.tensor(flat[offset:offset+count], dtype=torch.float64).reshape(shape))
            offset += count


def directions():
    return {
        "trunk_direction": [((1.0 if i % 2 == 0 else -1.0)/16.0) if i < 24 else 0.0 for i in range(80)],
        "heads_direction": [0.0 if i < 24 else (1.0 if (i-24) % 2 == 0 else -1.0)/16.0 for i in range(80)]
    }


def gradient_values(model):
    flat, presence, returned, failures = [], [], [], []
    for name, p in parameters(model):
        present = p.grad is not None
        presence.append({"name": name, "present": present})
        if not present:
            returned.append({"name": name, "values": None})
            failures.append("missing parameter gradient: "+name)
            continue
        row = [float(x) for x in p.grad.detach().reshape(-1).tolist()]
        returned.append({"name": name, "values": row})
        if not all(math.isfinite(x) for x in row):
            failures.append("nonfinite parameter gradient: "+name)
        flat.extend(row)
    if failures:
        error = ArithmeticError(failures[0])
        error.diagnostics = {"presence": presence, "returned_gradients": returned, "failures": failures}
        raise error
    if len(flat) != 80:
        raise AssertionError("gradient coordinate count")
    return flat, presence
