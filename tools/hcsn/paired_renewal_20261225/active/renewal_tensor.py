"""Transpose Green substitution for CPU and GPU. Parameter associations follow renewal_speech."""

import torch
from renewal_hit import green_factors, green
from renewal_speech import RHO, N, LAM, sequence


def factors(theta):
    return green_factors(theta, theta.new_tensor(1.0), N, LAM)


def state_y(theta, H, c):
    center = torch.arange(N - 1, device=theta.device) == N // 2 - 1
    p = center.to(theta.dtype)
    r = theta.new_zeros(())
    output = []
    for h, d in zip(H.unbind(1), c.unbind(1), strict=True):
        a = p + (RHO * r) * center
        t = (a[..., None] * h).sum((-2, -1))[..., None] / (
            1 - RHO * h[..., N // 2 - 1, :].sum(-1, True)
        )
        p = LAM * green(a + (RHO * t) * center, h, d)
        r = (1 - RHO) * (r + t)
        output.append(p)
    return torch.stack(output, 1)


def parameters(theta):
    mu, s = theta.unbind(-1)
    total = (16 * s).square()
    return (total + 16 * mu) / 1.6, (total - 16 * mu) / 1.6


def odds(y, theta):
    a, c = parameters(theta)
    q = torch.stack((a * y[..., -1], c * y[..., 0]), -1)
    return (q / y.sum(-1, True)).log()


def reference(theta):
    h = sequence(theta)
    return h.log() - torch.log1p(-h.sum(-1, keepdim=True))


def transpose(theta, H, C, Y, g):
    a, b = parameters(theta)
    # Input gradient is with respect to the log-odds, not the raw counts.
    adj = -g.sum(-1, True) / Y.sum(-1, True)
    end = g[..., 0] / (a * Y[..., -1])
    start = g[..., 1] / (b * Y[..., 0])
    w = torch.zeros_like(Y[:, 0])
    dr = torch.zeros_like(w[..., 0])
    out = []
    for j in reversed(range(theta.shape[1])):
        y = Y[:, j]
        h = H[:, j]
        dr = dr * (1 - RHO)
        left, right = start[:, j] + dr, end[:, j] + dr
        v = w + adj[:, j]
        v[..., 0] += b[:, j] * left
        v[..., -1] += a[:, j] * right
        raw = LAM * green(v * C[:, j], h, 1.0)
        s = h.sum(-1)
        pivot = raw[..., N // 2 - 1] / (1 - RHO * s[..., N // 2 - 1])
        w = raw + (RHO * pivot)[..., None] * s
        t = RHO * w[..., N // 2 - 1]
        dr = dr + t
        d = w[..., 1:] - w[..., :-1]
        da = y[..., -1] * (right + t - w[..., -1]) + (y[..., :-1] * d).sum(-1)
        db = y[..., 0] * (left + t - w[..., 0]) - (y[..., 1:] * d).sum(-1)
        out.append(
            torch.stack((10 * (da - db), 320 * theta[:, j, :, 1] * (da + db)), -1)
        )
    return torch.stack(out[::-1], 1)


class TensorWalk(torch.autograd.Function):
    @staticmethod
    def forward(ctx, theta, cache):
        H, C = factors(theta)
        y = state_y(theta, H, C)
        ctx.save_for_backward(theta, y if cache else None)
        return odds(y, theta)

    @staticmethod
    @torch.autograd.function.once_differentiable
    def backward(ctx, g):
        theta, y = ctx.saved_tensors
        H, C = factors(theta)
        if y is None:
            y = state_y(theta, H, C)
        return transpose(theta, H, C, y, g), None
