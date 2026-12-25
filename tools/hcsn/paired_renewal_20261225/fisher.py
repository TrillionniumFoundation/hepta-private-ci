"""One-vs-one analytic hidden writes. No teacher, optimizer or body backward."""

import torch
import torch.nn.functional as F

from paired import invert_speed
from write import set_weights


def directions(x, y, classes, ridge):
    pooled = x.mean(1)
    center = pooled.mean(0)
    sd = pooled.std(0, correction=0).clamp_min(1e-4)
    z = (pooled - center) / sd
    label = F.one_hot(y, classes).to(x)
    size = label.sum(0)
    if (size == 0).any():
        raise ValueError("missing class")
    mu = label.T @ z / size[:, None]
    residual = z - mu[y]
    cov = torch.einsum("nc,ni,nj->cij", label / size, residual, residual)
    i, j = torch.triu_indices(classes, classes, offset=1, device=x.device)
    eye = torch.eye(z.size(1), device=x.device, dtype=x.dtype)
    delta = mu[i] - mu[j]
    m = 0.5 * (cov[i] + cov[j]) + ridge * eye
    w = torch.linalg.solve(m, delta.unsqueeze(-1)).squeeze(-1)
    sep = (w * delta).sum(1)
    # Stabilized logit scale. Repeat weak pairs with the globally pooled covariance.
    hard = sep.argsort()[:9]
    wg = torch.linalg.solve(cov.mean(0) + ridge * eye, delta[hard].T).T
    w = torch.cat((w, wg))
    axis = torch.cat((delta, delta[hard]))
    midpoint = (mu[i] + mu[j]) * 0.5
    midpoint = torch.cat((midpoint, midpoint[hard]))
    scale = 0.5 * (w * axis).sum(1).clamp_min(0.05)
    w = (w / scale[:, None]) / sd
    bias = -(w * (center + midpoint * sd)).sum(1)
    return w.T, bias


@torch.no_grad()
def fisher_body(net, x, y, gain=0.75, ridge=0.1):
    lo, hi = invert_speed(x.new_tensor([0.15, 0.85]), net.table.to(x), net.mode, 26)
    for layer in net.body:
        w, b = directions(x, y, net.head.out_features, ridge)
        spacing = 0.5 * (hi - lo) * gain
        set_weights(
            layer, torch.cat((w * spacing, (b * spacing + 0.5 * (hi + lo))[None]))
        )
        x = net.layer(layer, x)[0]
    return x.mean(1)
