"""Dense price derivatives, time propagation and the sparse grouped Fisher."""

import argparse
from math import tanh
import numpy as np
import torch

import restart_jet as j


def verify(net, current, native):
    rng = np.random.default_rng(314)
    ids = np.vstack([j.base.encode(s) for s in (" e or e  e ", "To be, or n")])
    x = torch.tensor(np.eye(65)[ids], requires_grad=True)
    f = j.VariableLM(net, current)
    D = torch.tensor(rng.normal(size=x.shape), dtype=x.dtype)
    h = torch.tensor(rng.uniform(-1.0, 1.0, 65))
    theta = torch.zeros_like(h, requires_grad=True)
    z, s = f(x * (1 + theta))
    dt, dg = torch.autograd.grad(
        (z * D).sum(), (theta, f.gains), retain_graph=True, allow_unused=True
    )
    dx = torch.autograd.grad((z[0, -1] * D[0, -1]).sum(), x)[0]
    older = abs(float(dx[0, 0, 1]))
    assert dt.abs().max() > 1.0e-3
    assert dg is None or float(dg.abs().max()) < 1.0e-9
    assert older < 1.0e-11 if current else older > 1.0e-6
    eps = 1.0e-5
    with torch.no_grad():
        ref = j.base.BoundaryLM(net)(x)[0]
        assert float(abs(z - ref).max()) < 1.0e-10
        left, carry = f(x[:, :4])
        right, out = f(x[:, 4:], carry)
        assert torch.equal(z, torch.cat([left, right], 1)) and torch.equal(s.residual, out.residual)
        changed = x.clone()
        changed[:, 7:] = 0.4
        assert torch.equal(f(changed)[0][:, :7], z[:, :7])
        fd = (f(x * (1 + eps * h))[0] - f(x * (1 - eps * h))[0]) / (2 * eps)
        err = abs(float((D * fd).sum() - dt @ h))
        assert err < 1.0e-5
        u = torch.zeros_like(x)
        u[0, 0, 1] = 1.0
        fd1 = (f(x + eps * u)[0] - f(x - eps * u)[0]) / (2 * eps)
        assert abs(float((D[0, -1] * fd1[0, -1]).sum() - dx[0, 0, 1])) < 1.0e-6
    print("current", current, "early", older, "fd", err, "slope", float(dt.abs().max()))
    if not native:
        return
    plan = j.Plan(net, ids)
    J = plan.jacobian(current)
    vec = np.einsum("ij,ijk->k", D.numpy().reshape(-1, 65), J)
    vjp = abs(vec - dt.numpy()).max()
    jvp = abs(J @ h.numpy() - fd.numpy().reshape(-1, 65)).max()
    assert vjp < 2.0e-6 and jvp < 2.0e-6
    labels = rng.integers(65, size=ids.shape)
    g, F = plan.information(labels, current)
    p = plan.predict(np.zeros(65), current)
    L = J * np.sqrt(p[:, :, None])
    a = np.einsum("ia,iaj->ij", p, J)
    grad = (a - J[np.arange(ids.size), labels.ravel()]).mean(0)
    fisher = (np.einsum("iaj,iak->jk", L, L) - a.T @ a) / ids.size
    group = max(abs(g - grad).max(), abs(F - fisher).max())
    assert group < 1.0e-11
    largest = 0.0
    with torch.no_grad():
        for u in (np.zeros(65), np.full(65, 0.05), np.full(65, -0.05), 0.05 * h.numpy()):
            gt = plan.scan(u, current)
            active = plan.slots != plan.cells
            assert not gt[~active].any()
            assert abs(gt[active] - 1.0).max() < 5.52 * abs(u).max() + 1.0e-13
            dense = f(x * torch.from_numpy(1 + u))[0].numpy().reshape(-1, 65)
            largest = max(largest, abs(dense - plan.scores(gt)).max())
    assert largest < 2.0e-6
    print("native", vjp, jvp, group, largest)
    for u in (np.full(65, 0.051), np.full(65, np.nan), np.zeros(64)):
        try:
            plan.scan(u)
        except ValueError:
            pass
        else:
            raise AssertionError("out of range")


def continuous(net):
    f = j.VariableLM(net)
    x = torch.tensor(np.eye(65)[j.base.encode("eeeee")])
    x = x * 0.56 + 0.44 * torch.tensor(np.eye(65)[j.base.encode("     ")])
    x.requires_grad_()
    q = torch.linspace(-1.0, 1.0, 65, dtype=x.dtype)

    def loss(a):
        return f(a)[0][0, -1].softmax(0) @ q

    grad, dg = torch.autograd.grad(loss(x), (x, f.gains))
    assert abs(dg).min() > 1.0e-7
    eps = 1.0e-5
    h = torch.roll(x.detach(), 1, -1) - x.detach()
    with torch.no_grad():
        fd = (loss(x + eps * h) - loss(x - eps * h)) / (2 * eps)
        assert abs(fd - (grad * h).sum()) < 1.0e-5
        print("continuous", float(fd), dg.tolist())


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--native", action="store_true")
    args = p.parse_args()
    torch.set_num_threads(1)
    A = tanh(4 * (0.5 - 4 * 0.05) - 0.518)
    assert 0.007 + 0.013 * A - 0.003 * (1 + j.BETA) > j.wire.WIDTH * (1 - j.wire.constants()[2] / 2)
    assert 0.875 + 0.125 * 1.8 * j.BETA <= 0.9651
    net = j.base.load()
    for current in (True, False):
        verify(net, current, args.native)
    continuous(net)
