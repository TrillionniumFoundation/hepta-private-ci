"""First-order CPU float64 bridge for the endogenous-contact profile.

Coordinates: r, delta, tax, coupon, principal, sigma, liquidity, maturity, x.
Outputs: B, endogenous alpha, equity/B, aggregate credit pressure. Alpha is
solved by the model. This process bridge is a derivative reference, not a
high-throughput backend. CUDA, Hessians, vmap and torch.compile are unsupported.
"""
import json
from pathlib import Path
import subprocess

import torch


class _Contact(torch.autograd.Function):
    @staticmethod
    def forward(ctx, coordinates, executable):
        if coordinates.device.type != "cpu" or coordinates.dtype != torch.float64:
            raise ValueError("contact coordinates require CPU float64")
        if coordinates.ndim < 1 or coordinates.shape[-1] != 9 or not coordinates.numel():
            raise ValueError("expected nonempty [..., 9] contact coordinates")
        if not bool(torch.isfinite(coordinates).all()):
            raise ValueError("nonfinite contact coordinates")
        rows = coordinates.detach().reshape(-1, 9).tolist()
        if len(rows) > 4096:
            raise ValueError("contact bridge batch exceeds 4096 rows")
        binary = str(Path(executable).resolve(strict=True))
        values, jacobians = [], []
        for start in range(0, len(rows), 128):
            chunk = rows[start : start + 128]
            payload = "".join(" ".join(format(v, ".17g") for v in row) + "\n" for row in chunk)
            result = subprocess.run([binary], input=payload, text=True, capture_output=True,
                                    timeout=30, check=False)
            if result.returncode:
                raise ValueError("native contact rejected input: " + result.stderr.strip())
            decoded = [json.loads(line) for line in result.stdout.splitlines()]
            if len(decoded) != len(chunk):
                raise RuntimeError("native contact row count mismatch")
            values.extend(row["values"] for row in decoded)
            jacobians.extend(row["jacobian"] for row in decoded)
        value = torch.tensor(values, dtype=torch.float64)
        jacobian = torch.tensor(jacobians, dtype=torch.float64)
        if value.shape != (len(rows), 4) or jacobian.shape != (len(rows), 4, 9):
            raise RuntimeError("native contact response shape mismatch")
        if not bool(torch.isfinite(value).all() and torch.isfinite(jacobian).all()):
            raise RuntimeError("nonfinite native contact response")
        ctx.save_for_backward(jacobian)
        ctx.input_shape = coordinates.shape
        return value.reshape(*coordinates.shape[:-1], 4)

    @staticmethod
    def backward(ctx, output_gradient):
        if torch.is_grad_enabled():
            raise RuntimeError("native contact supports first-order derivatives only; create_graph=True unsupported")
        (jacobian,) = ctx.saved_tensors
        gradient = torch.einsum("no,noi->ni", output_gradient.reshape(-1, 4), jacobian)
        return gradient.reshape(ctx.input_shape), None


def contact_values(coordinates, executable):
    """C1 values across x=0 on the admitted local profile; no Hessian support."""
    return _Contact.apply(coordinates, str(executable))


def asset_values(parameters, assets, executable):
    """Total first derivatives at fixed V, including endogenous B and alpha.

    Both inputs require CPU float64. Batch dimensions broadcast. These contact
    channels have two-sided first derivatives at V=B, provided nearby physical
    parameters remain admitted. They are generally not twice differentiable.
    """
    if parameters.ndim < 1 or parameters.shape[-1] != 8:
        raise ValueError("expected [..., 8] free physical parameters")
    if parameters.device.type != "cpu" or parameters.dtype != torch.float64:
        raise ValueError("contact parameters require CPU float64")
    if assets.device.type != "cpu" or assets.dtype != torch.float64:
        raise ValueError("contact assets require CPU float64")
    if not bool(torch.isfinite(assets).all() and (assets > 0).all()):
        raise ValueError("contact assets must be finite and positive")
    shape = torch.broadcast_shapes(parameters.shape[:-1], assets.shape)
    physical, asset = parameters.expand(*shape, 8), assets.expand(shape)
    reference = torch.cat((physical, torch.zeros((*shape, 1), dtype=torch.float64)), -1)
    boundary = contact_values(reference, executable)[..., 0]
    distance = torch.log(asset / boundary)
    return contact_values(torch.cat((physical, distance.unsqueeze(-1)), -1), executable)
