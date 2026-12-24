"""Construct new hidden weights from labels by inverting feasible boundary paths."""

import torch
from torch.nn.functional import one_hot

from model import ADAPT, BETA, CALL, FEEDBACK, PANIC, REST, RHO, SPAN, ZETA


def inverse(fields, targets):
    """Given topologically ordered b*, recover the exact per-frame drive.

    Only use the prequalified decreasing branch. Never extrapolate past a fold.
    """
    desired = targets.double()
    if not torch.isfinite(desired).all():
        raise ValueError("nonfinite boundary target")
    old = torch.cat((torch.zeros_like(desired[:, :1]), desired[:, :-1]), 1)
    required = (desired - (1 - ZETA) * old) / ZETA
    lo, hi = torch.full_like(required, 0.06), torch.full_like(required, 0.46)

    def target(x):
        c, p = fields.delta(x, "hx")
        return CALL * c + PANIC * p

    if (required > target(lo)).any() or (required < target(hi)).any():
        raise ValueError("unreachable boundary increment")
    for _ in range(42):
        mid = (lo + hi) / 2
        larger = target(mid) > required
        lo, hi = torch.where(larger, mid, lo), torch.where(larger, hi, mid)
    x = (lo + hi) / 2
    y = torch.atanh((x - REST) / SPAN)
    p = fields.delta(x, "hx")[1]
    a = prev = torch.zeros_like(x[:, 0])
    drive = []
    for v, b, risk in zip(y.unbind(1), old.unbind(1), p.unbind(1)):
        drive.append((v - RHO * prev) / (1 - RHO) + FEEDBACK * b - a)
        a = (1 - BETA) * a + BETA * ADAPT * risk
        prev = v
    return torch.stack(drive, 1)


def solve(x, y, reg):
    """Fit sum squared residuals / n + reg * squared slope norm, free intercept."""
    mx, my = x.mean(0), y.mean(0)
    z = x - mx
    w = torch.linalg.solve(
        z.T @ z + len(x) * reg * torch.eye(z.shape[1], dtype=z.dtype), z.T @ (y - my)
    )
    return w, my - mx @ w


@torch.no_grad()
def direct(model, x, labels, hidden):
    from model import Fields, flow

    diagnostic = []
    if hidden:
        fields = Fields()
    for layer in model.blocks:
        if hidden:
            # A class code is shared across examples, no held-out label enters.
            shape = (10, x.shape[1], layer.out_features)
            code = 0.048 * (2 * torch.randint(2, shape) - 1).double()
            d = inverse(fields, code)
            err = (flow(fields, d)[0] * 0.1 - code).abs().max()
            if err > 1e-10:
                raise ArithmeticError("inverse trajectory mismatch")
            z = x.flatten(0, 1).double()
            target = d[labels].flatten(0, 1)
            w, bias = solve(z, target, 0.01)
            fitted = z @ w + bias
            # Amplification is part of the initializer. Re-evaluate the achieved trajectory.
            gain = 0.65 / fitted.std(0, correction=0).clamp_min(0.01)
            layer.weight.copy_((w * gain).T)
            layer.bias.copy_((bias - fitted.mean(0)) * gain)
            diagnostic.append(
                dict(
                    inverse_error=err.item(),
                    projection_rmse=(target - fitted).square().mean().sqrt().item(),
                )
            )
        x = model.layer(layer(x))
        if hidden:
            diagnostic[-1]["realized_rmse"] = (0.1 * x - code[labels]).square().mean().sqrt().item()
    z = x.flatten(1).double()
    scale = z.std(0, correction=0).clamp_min(1e-4)
    w, b = solve(z / scale, one_hot(labels, model.head.out_features).double(), 0.02)
    model.head.weight.copy_((w / scale[:, None]).T)
    model.head.bias.copy_(b)
    return diagnostic
