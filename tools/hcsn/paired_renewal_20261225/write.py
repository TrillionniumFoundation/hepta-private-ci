"""Direct local weight changes and a separate label-only layerwise fit."""

import torch
import torch.nn.functional as F

from paired import decode, invert_speed, propagate, speed


def matrix(x):
    return F.pad(x, (0, 1), value=1.0)


def set_weights(layer, w):
    layer.weight.copy_(w[:-1].T)
    layer.bias.copy_(w[-1])


@torch.no_grad()
def protected_edit(w, keys, target_wire, anchors, table, tol=1e-8):
    """Cold hx layer. Homogeneous-coordinate W, keys and preserved preactivations."""
    if w.dtype != torch.float64 or not 0 < tol < 1:
        raise ValueError("use float64 and positive tolerance < 1")
    if keys.ndim != 3 or target_wire.shape != (*keys.shape[:2], 2 * w.shape[1]):
        raise ValueError("key and target layout")
    if anchors.ndim != 2 or anchors.size(1) != w.size(0) or keys.size(2) != w.size(0):
        raise ValueError("homogeneous coordinate dimension")
    if not all(torch.isfinite(a).all() for a in (w, keys, target_wire, anchors, table)):
        raise ValueError("nonfinite values")

    def check(x, y, why):
        if not torch.isfinite(x).all() or (x.numel() and (x - y).abs().max() > tol):
            raise ValueError(why)

    v = decode(target_wire)
    u = invert_speed(v, table)
    check(propagate(v)[0], target_wire, "inconsistent phase contrast")
    k = keys.flatten(0, 1)
    # Exact SVD nullspace in real arithmetic. Recheck both constraints numerically.
    _, s, vh = torch.linalg.svd(
        anchors, full_matrices=anchors.size(0) < anchors.size(1)
    )
    threshold = s[:1] * max(anchors.shape) * torch.finfo(w.dtype).eps
    basis = vh[int((s > threshold).sum()) :].T
    residual = u.flatten(0, 1) - k @ w
    change = basis @ (torch.linalg.pinv(k @ basis) @ residual)
    new = w + change
    check(anchors @ new, anchors @ w, "preservation residual")
    check(k @ new, u.flatten(0, 1), "unreachable shared weights")
    check(propagate(speed(keys @ new, table))[0], target_wire, "boundary replay")
    return new


def normalized_solve(x, y, penalty):
    """Ridge on centered, scaled features with an unpenalized intercept."""
    mu = x.mean(0)
    std = x.std(0, correction=0).clamp_min(1e-4)
    z = (x - mu) / std
    eye = torch.eye(z.size(1), device=x.device, dtype=x.dtype)
    w = torch.linalg.solve(
        z.T @ z / len(z) + penalty * eye, z.T @ (y - y.mean(0)) / len(z)
    )
    w = w / std[:, None]
    return torch.cat((w, (y.mean(0) - mu @ w).unsqueeze(0)))


@torch.no_grad()
def label_body(net, x, y, seed):
    """Proxy speeds from labels, one fit per temporal view. No learned teacher."""
    rng = torch.Generator(device=x.device).manual_seed(seed + 817)
    target = x.new_tensor([0.15, 0.85])
    levels = invert_speed(target, net.table.to(x), net.mode, iterations=26)
    for layer in net.body:
        if x.size(1) % 2 or layer.out_features % 4:
            raise ValueError("four equal groups and an even number of frames required")
        views = (
            x.mean(1),
            x[:, : x.size(1) // 2].mean(1),
            x[:, x.size(1) // 2 :].mean(1),
            x[:, ::2].mean(1),
        )
        # Balanced class codes. Each column assigns half the classes to each level.
        scores = torch.rand(
            (net.head.out_features, layer.out_features), generator=rng, device=x.device
        )
        classes = (scores.argsort(0).argsort(0) < net.head.out_features // 2).long()
        codes = levels[classes][y]
        weights = [
            normalized_solve(a, b, 0.04) for a, b in zip(views, codes.chunk(4, 1))
        ]
        set_weights(layer, torch.cat(weights, 1))
        x = net.layer(layer, x)[0]
    return x.mean(1)
