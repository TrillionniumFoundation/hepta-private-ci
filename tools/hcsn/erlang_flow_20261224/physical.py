"""A physical-time network with live, continuous interlayer boundaries at every RK stage."""

import json
import numpy as np
from scipy.integrate import solve_ivp
import torch
from torch import nn
from cell import channels, K, B, A, U, W


class Physical(nn.Module):
    """Layer widths can differ. The driver is constant on each input interval."""

    def __init__(self, sizes):
        super().__init__()
        self.layers = nn.ModuleList(
            [
                nn.Linear(left, right)
                for left, right in zip(sizes[:-1], sizes[1:], strict=True)
            ]
        )
        if not self.layers or min(sizes) < 1:
            raise ValueError("positive widths and at least one layer required")
        self.clock = nn.Parameter(torch.full((len(self.layers),), -0.8))

    def send(self, i, b, margin, drive, h):
        return 6 * (b - 0.375)

    def observe(self, input_frame, state):
        return state[-1][0]

    def rhs(self, input_frame, state):
        out = []
        u = input_frame
        for i, (layer, z) in enumerate(zip(self.layers, state, strict=True)):
            b, a, h = z.unbind(0)
            drive = layer(u)
            margin = 0.36 - drive - 3 * (b - h)
            c, p, f = channels(margin)
            j = a * f
            rate = 0.05 + 0.6 * torch.sigmoid(self.clock[i])
            out.append(
                torch.stack(
                    (
                        0.75 * ((3 * c + 9 * p + 4 * j) / 16 - b),
                        0.5 * (1 - a) - j,
                        rate * (b - h),
                    )
                )
            )
            u = self.send(i, b, margin, drive, h)
        return out

    def forward(self, x, dt, state=None, steps=4):
        if (
            not isinstance(steps, int)
            or steps <= 0
            or not len(x)
            or dt.shape != (len(x),)
            or not torch.isfinite(dt).all()
            or (dt <= 0).any()
            or (dt > steps * 0.2).any()
        ):
            raise ValueError("positive intervals and substeps <= .2 required")
        if state is None:
            state = [
                x.new_full((3, *x.shape[1:-1], m.out_features), 0.5)
                for m in self.layers
            ]
        trace = []
        for u, duration in zip(x, dt, strict=True):
            d = duration / steps
            for _ in range(steps):

                def shift(z, k, step):
                    return [v + step * t for v, t in zip(z, k, strict=True)]

                k1 = self.rhs(u, state)
                k2 = self.rhs(u, shift(state, k1, d / 2))
                k3 = self.rhs(u, shift(state, k2, d / 2))
                k4 = self.rhs(u, shift(state, k3, d))
                state = [
                    v + d * (p + 2 * q + 2 * r + s) / 6
                    for v, p, q, r, s in zip(state, k1, k2, k3, k4, strict=True)
                ]
            trace.append(self.observe(u, state))
        return torch.stack(trace), state


def oracle(flat):
    # Independent continuous reference for a 2 -> 2 -> 1 example.
    clocks = flat[:2]
    w1 = flat[2:6].reshape(2, 2)
    b1 = flat[6:8]
    w2 = flat[8:10].reshape(1, 2)
    b2 = flat[10:11]
    seq = flat[11:19].reshape(4, 2)
    times = flat[19:]
    low, high = 100.0, -100.0

    def drive(z, v, k):
        nonlocal low, high
        b, a, h = z
        margin = 0.36 - v - 3 * (b - h)
        low = min(low, margin)
        high = max(high, margin)
        y = max(0.0, margin)
        t = np.exp(-y)
        c = 1 + (-K * t / 4 + A * t**3 + (U + W * y) * t**4) / B
        p = (1 + 3 * y) * t**3
        f = (0.625 + 0.5 * y) * t**2 if margin >= 0 else 1 - 0.375 * np.exp(2 * margin)
        j = a * f
        return [
            0.75 * ((3 * c + 9 * p + 4 * j) / 16 - b),
            0.5 * (1 - a) - j,
            (0.05 + 0.6 / (1 + np.exp(-k))) * (b - h),
        ]

    def rhs(_, z):
        q = w1 @ u + b1
        v = w2 @ (6 * (z[[0, 3]] - 0.375)) + b2
        return (
            drive(z[:3], q[0], clocks[0])
            + drive(z[3:6], q[1], clocks[0])
            + drive(z[6:], v[0], clocks[1])
        )

    z = np.full(9, 0.5)
    out = []
    for u, d in zip(seq, times, strict=True):
        r = solve_ivp(
            rhs, (0, d), z, method="DOP853", max_step=0.03, atol=2.0e-14, rtol=2.0e-13
        )
        if not r.success:
            raise ArithmeticError("ODE solve")
        z = r.y[:, -1]
        out.append(z[6])
    return np.array(out), [low, high]


def check():
    model = Physical([2, 2, 1]).double()
    raw = torch.tensor(
        [-0.65, -0.9, 0.62, -0.1, -0.3, 0.7, 0.05, -0.03, 0.47, -0.28, 0.1],
        dtype=torch.double,
    )
    torch.nn.utils.vector_to_parameters(raw, model.parameters())
    x = torch.tensor(
        [[0.68, -0.2], [0.75, 0.21], [-0.2, 0.65], [-0.9, 0.6]],
        dtype=torch.double,
        requires_grad=True,
    )
    dt = torch.tensor([0.38, 0.4, 0.31, 0.49], dtype=torch.double, requires_grad=True)
    args = [*model.parameters(), x, dt]
    flat = torch.cat([p.flatten() for p in args]).detach().numpy()
    ref, rng = oracle(flat)
    assert rng[0] < 0 < rng[1]
    seed = torch.tensor([0.7, -0.1, 1.0, 0.55], dtype=torch.double)
    fd = []
    for d in np.eye(len(flat)) * 1.0e-5:
        fd.append(seed.numpy() @ (oracle(flat + d)[0] - oracle(flat - d)[0]) / 2.0e-5)

    def measure(n, chunked):
        if chunked:
            first, carry = model(x[:2], dt[:2], steps=n)
            last, _ = model(x[2:], dt[2:], carry, steps=n)
            y = torch.cat((first, last))
        else:
            y, _ = model(x, dt, steps=n)
        grad = torch.autograd.grad(y[:, 0] @ seed, args)
        return y.detach().numpy()[:, 0], torch.cat([g.flatten() for g in grad]).numpy()

    rows = []
    for n in (4, 8, 16, 32, 64):
        out, grad = measure(n, False)
        rows.append(
            dict(steps=n, output=max(abs(out - ref)), gradient=max(abs(grad - fd)))
        )
    partial, g = measure(n, True)
    assert np.allclose(g, grad, atol=1.0e-12, rtol=0.0) and np.allclose(
        out, partial, atol=1.0e-12, rtol=0.0
    )
    assert rows[-1]["output"] < 1.0e-6 and rows[-1]["gradient"] < 0.0001
    return dict(
        coordinates=len(fd),
        margin_range=rng,
        refinement=rows,
        gradient_chunk=max(abs(g - grad)),
        forward_chunk=max(abs(partial - out)),
        time_derivatives=grad[-4:].tolist(),
    )


if __name__ == "__main__":
    print(json.dumps(check(), indent=2, allow_nan=False))
