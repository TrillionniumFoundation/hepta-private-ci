"""First-order CPU/FP64 autograd for the bounded native HX value channels.

This reference bridge launches the scalar research executable in bounded batches.
It is for derivative/integration qualification, not a high-throughput backend.
The executed native Jacobian is used as-is: no surrogate derivative or clipping.
The five outputs are boundary, equity, first-hit F, discounted first-hit G, debt.
"""

import json
from pathlib import Path
import subprocess

import torch


class _NativeValues(torch.autograd.Function):
    @staticmethod
    def forward(ctx, coordinates, executable):
        if coordinates.device.type != "cpu" or coordinates.dtype != torch.float64:
            raise ValueError("native HX bridge requires CPU float64 coordinates")
        if coordinates.ndim < 1 or coordinates.shape[-1] != 10 or not coordinates.numel():
            raise ValueError("expected nonempty [..., 10] coordinates")
        if not bool(torch.isfinite(coordinates).all()):
            raise ValueError("nonfinite coordinates")
        binary = str(Path(executable).resolve(strict=True))
        rows = coordinates.detach().reshape(-1, 10).tolist()
        if len(rows) > 4096:
            raise ValueError("bridge batch exceeds 4096 rows")
        values, jacobians = [], []
        for start in range(0, len(rows), 128):
            chunk = rows[start : start + 128]
            request = "".join(" ".join(format(v, ".17g") for v in row) + "\n" for row in chunk)
            call = subprocess.run(
                [binary], input=request, capture_output=True, text=True, timeout=30, check=False
            )
            if call.returncode:
                raise ValueError(f"native HX rejected coordinates: {call.stderr.strip()}")
            decoded = [json.loads(line) for line in call.stdout.splitlines()]
            if len(decoded) != len(chunk):
                raise RuntimeError("native HX returned a different row count")
            values.extend(row["values"] for row in decoded)
            jacobians.extend(row["jacobian"] for row in decoded)
        value = torch.tensor(values, dtype=torch.float64)
        jacobian = torch.tensor(jacobians, dtype=torch.float64)
        if value.shape != (len(rows), 5) or jacobian.shape != (len(rows), 5, 10):
            raise RuntimeError("native HX response shape mismatch")
        if not bool(torch.isfinite(value).all() and torch.isfinite(jacobian).all()):
            raise RuntimeError("native HX returned nonfinite data")
        ctx.save_for_backward(jacobian)
        ctx.input_shape = coordinates.shape
        return value.reshape(*coordinates.shape[:-1], 5)

    @staticmethod
    def backward(ctx, output_gradient):
        # Reject graph-building gradients before any analytic outer coordinate
        # transform can produce a partial Hessian with the native Jacobian
        # incorrectly treated as constant. once_differentiable alone does not
        # prevent that failure in asset_values when only assets require grad.
        if torch.is_grad_enabled():
            raise RuntimeError(
                "native HX bridge supports first-order derivatives only; "
                "create_graph=True is unsupported"
            )
        (jacobian,) = ctx.saved_tensors
        gradient = torch.einsum("no,noi->ni", output_gradient.reshape(-1, 5), jacobian)
        return gradient.reshape(ctx.input_shape), None


def log_distance_values(coordinates, executable):
    """Differentiate at fixed x=log(V/B), in native physical-coordinate order.

    Coordinates: r, payout, recovery, tax, coupon, principal, sigma, liquidity,
    maturity, x. At x=0 the native risk channels return continuation right
    derivatives, not derivatives of a constant default-region extension.
    create_graph=True is explicitly rejected. Second-order derivatives, CUDA,
    vmap and torch.compile are not supported.
    """
    return _NativeValues.apply(coordinates, str(executable))


def asset_values(parameters, assets, executable):
    """Evaluate with total derivatives at fixed asset V, including dB/dtheta.

    Both arguments must be CPU float64 tensors. Batch dimensions broadcast.
    The existing native profile rejects states below the endogenous boundary.
    At V=B, risk tangents describe directions remaining in the continuation
    region, not two-sided derivatives in every physical-parameter direction.
    """
    if parameters.ndim < 1 or parameters.shape[-1] != 9:
        raise ValueError("expected [..., 9] physical parameters")
    if parameters.device.type != "cpu" or parameters.dtype != torch.float64:
        raise ValueError("parameters require CPU float64")
    if assets.device.type != "cpu" or assets.dtype != torch.float64:
        raise ValueError("assets require CPU float64")
    if not bool(torch.isfinite(assets).all() and (assets > 0).all()):
        raise ValueError("assets must be finite and positive")
    shape = torch.broadcast_shapes(parameters.shape[:-1], assets.shape)
    physical = parameters.expand(*shape, 9)
    asset = assets.expand(shape)
    # B is independent of x. This call retains its actual physical derivatives.
    reference = torch.cat((physical, torch.full((*shape, 1), 0.02, dtype=torch.float64)), -1)
    boundary = log_distance_values(reference, executable)[..., 0]
    distance = torch.log(asset / boundary)
    return log_distance_values(torch.cat((physical, distance.unsqueeze(-1)), -1), executable)
