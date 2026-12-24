"""Full-matrix oracle and nonlinear error checks for moment-only hidden edits."""

import json
import torch
from torch import nn
from torch.nn.functional import one_hot

from hepta_flow import BoundaryFlow
from moment_editor import moments, fit_moments, apply_proxy, chart, refit_nonlinear


class Message(nn.Module):
    def __init__(self):
        super().__init__()
        self.flow = BoundaryFlow(dtype=torch.double)

    def forward(self, x):
        return self.flow(x).message


class Direct(nn.Module):
    def __init__(self, d, w):
        super().__init__()
        self.layer = nn.Linear(d, w, dtype=torch.double)
        self.head = nn.Linear(8 * w, 10, dtype=torch.double)
        self.node = Message()

    def encode(self, x):
        return self.node(self.layer(x)).flatten(1)

    def forward(self, x):
        return self.head(self.encode(x))


def oracle(h, y, e):
    # Independent least squares with augmented rows for ridge regularization.
    n, p = h.shape
    std, mean = torch.std_mean(h, 0, correction=0)
    std = std.clamp_min(1e-3)
    Z = (h - mean) / std
    rows = torch.eye(p, dtype=h.dtype) * (0.005 * n) ** 0.5
    A = torch.cat([Z, rows])
    Y = one_hot(y, 10).double()
    mu = Y.mean(0)
    B = torch.cat([Y - mu, Y.new_zeros(p, 10)])
    beta = torch.linalg.lstsq(A, B, driver="gels").solution
    return mu + ((e - mean) / std) @ beta


@torch.no_grad()
def run(n, d, w):
    x = torch.randn(n, 8, d, dtype=torch.double)
    x[..., 2] = x[..., 0]
    x[..., 4] = 0.55
    y = torch.randperm(n) % 10
    old = moments(x[y < 5], y[y < 5])
    new = moments(x[y >= 5], y[y >= 5])
    snapshot = tuple(t.clone() for t in old)
    merged = old.merge(new)
    full = moments(x, y)
    assert old.n + new.n == merged.n == n
    for t, u, v, k in zip(snapshot, old, merged, full, strict=True):
        assert torch.equal(t, u)
        torch.testing.assert_close(v, k, atol=1e-10, rtol=1e-10)
    p = fit_moments(merged, 11, width=w)
    assert p.residual < 1e-9
    e = torch.randn(12, 8, d, dtype=torch.double)
    e[..., 2] = e[..., 0]
    e[..., 4] = 0.55
    z = lambda t: (t @ p.transform + p.bias).flatten(1)
    direct = z(e) @ p.coef + p.intercept
    actual = oracle(z(x), y, z(e))
    affine_error = float((direct - actual).abs().max())
    assert affine_error < 1e-9
    model = Direct(d, w)
    zero, J = chart(model.node)
    _, Jhalf = chart(model.node, 5e-5)
    # Independent derivative check, never used to write weights.
    with torch.enable_grad():
        ref = torch.autograd.functional.jacobian(
            lambda a: model.node(a.reshape(1, 8, 1)).flatten(), torch.zeros(8, dtype=torch.double)
        )
    slope = float((ref - J).abs().max())
    assert slope < 1e-6 and (J - Jhalf).abs().max() < 1e-6
    errors = []
    for gain in (0.02, 0.01, 0.005, 0.0025):
        apply_proxy(model, p, (zero, J), gain)
        q = model(e)
        explicit = torch.linalg.solve(J, (model.node(model.layer(e)) - zero[None, :, None])) / gain
        projected = explicit.flatten(1) @ p.coef + p.intercept
        torch.testing.assert_close(projected, q, rtol=1e-9, atol=1e-9)
        errors.append(float((q - direct).square().mean().sqrt()))
    assert all(0.40 < a / b < 0.60 for a, b in zip(errors[1:], errors))
    residual = refit_nonlinear(model, x, y)
    check = oracle(model.encode(x), y, model.encode(e))
    replay_error = float((model(e) - check).abs().max())
    assert residual < 1e-9 and replay_error < 1e-9
    return dict(
        n=n,
        d=d,
        w=w,
        affine_error=affine_error,
        slope=slope,
        nonlinear=errors,
        replay_error=replay_error,
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.manual_seed(912)
    print(json.dumps([run(29, 14, 7), run(380, 24, 10), run(91, 8, 8)], indent=2))
