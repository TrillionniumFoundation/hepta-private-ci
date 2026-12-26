"""Differentiate an explicitly expanded outcome law, including empty signal cells."""

import hashlib
import json
from pathlib import Path

import numpy as np
import torch

import certificate
import coupled
import pooled

HERE = Path(__file__).resolve().parent


def reference(q, book):
    # Compare dJ/dQ with a state-by-state implementation with separate success draws.
    t = torch.tensor(q, requires_grad=True)
    s = book.solution
    pi = s.mix() / s.counts[:, None]
    x = torch.zeros_like(t[:, :, 0])
    for hit in (0, 1):
        mass = t[:, :, 0] if hit else 1 - t[:, :, 0]
        y = torch.cat([torch.full_like(mass[:, :, None], hit), t[:, :, 1:]], dim=2)
        x = x + mass * torch.exp(-2 * (y.mean(2) + y.amin(2)))
    j = 0
    for b in range(4):
        root = book.root == b
        total = root.sum()
        h = 0.0
        for z in range(4):
            target = root & (book.signal == z)
            cnt = target.sum() + book.tau * total / 4
            a = cnt / (total * (1 + book.tau))
            mq = (x[target].sum(0) + book.tau / 4 * x[root].sum(0)) / cnt
            u = 0.0
            for k, weight in enumerate(pi[b]):
                if not weight:
                    continue
                if k == 0:
                    u += weight * (1 - mq[0]) / 4
                    continue
                v = 1 if k < 5 else 2
                bit = z % 2 if v == 1 else z // 2
                second = (k - 1) % 4 in (bit + 1, 3)
                lost = (1 - np.exp(1 / 32) * mq[0]) / 4
                if second:
                    result = (1 - np.exp(2 / 32) * (mq[v] + 7 * mq[3]) / 8) / 4
                else:
                    result = (1 - np.exp(1 / 32) * mq[v]) / 4
                u += weight * (lost + 7 * result) / 8
            h += a * u * (1 - u)
        j += (total / len(q)) * h * (1 - h)
    return float(j.detach()), torch.autograd.grad(j, t)[0].numpy()


def examples():
    b = np.repeat(np.arange(4), 4)
    z = np.tile(np.arange(4), 4)
    m = np.full((16, 4), 0.5)
    old = coupled.solve(b, z, m)
    nxt = m + np.where(z % 2 == 0, -0.35, 0.32)[:, None]
    c = old.certificate(nxt)
    new = coupled.solve(b, z, nxt)
    c["optimized_gain"] = new.price - old.price
    if (
        c["linear"] <= 0
        or c["optimized_gain"] >= 0
        or np.any(new.solution.mix()[:, 1:])
    ):
        raise ValueError("missing cautionary example")
    mid = m.copy()
    mid[:, 1] *= (8 * np.exp(-1 / 32) - 1) / 7

    def f(dx):
        x = mid.copy()
        x[:, 1] += dx
        return coupled.solve(b, z, x).price

    delta = 1.0e-5
    left = (f(0) - f(-delta)) / delta
    right = (f(delta) - f(0)) / delta
    if not (left < -0.03 and abs(right) < 1.0e-9):
        raise ValueError("missing corner")
    return {"linear_only": c, "tie": {"left": left, "right": right, "step": delta}}


def check():
    torch.set_num_threads(1)
    rng = np.random.default_rng(45680)
    size = 96
    errors = np.zeros(6)
    absent = 0
    doubles = 0
    mixed = 0
    for trial in range(size):
        n = int(rng.integers(8, 120))
        b = np.r_[np.arange(4), rng.integers(4, size=n - 4)]
        z = rng.integers(4, size=n)
        absent += int(np.sum(np.bincount(4 * b + z, minlength=16) == 0))
        q = rng.uniform(0.12, 0.89, (n, 4, 4))
        if trial % 4 == 0:
            q[:, 3] = 1 - (1 - q[:, 3]) / 3
        m = coupled.moment(q)
        a = coupled.solve(b, z, m)
        doubles += int(np.any(a.solution.mix()[:, [2, 3, 4, 6, 7, 8]]))
        mixed += int(len(a.solution.tickets) > 1)
        _, gap, _ = certificate.bound(
            a.solution.report(), a.group.tolist(), a.table.tolist()
        )
        if gap > 1.0e-9:
            raise ArithmeticError("weak bound")
        value, grad = reference(q, a)
        dq = rng.normal(size=q.shape)
        dx = rng.normal(size=m.shape)
        step = 1.0e-6
        dm = (coupled.moment(q + step * dq) - coupled.moment(q - step * dq)) / (
            2 * step
        )
        finite = (a.fixed(m + step * dx) - a.fixed(m - step * dx)) / (2 * step)
        other = rng.uniform(0.05, 0.95, m.shape)
        info = a.certificate(other)
        second = coupled.solve(b, z, other)
        errors = np.maximum(
            errors,
            np.abs(
                [
                    a.price - value,
                    finite - (dx * a.derivative).sum(),
                    (dq * grad).sum() - (dm * a.derivative).sum(),
                    (info["linear"] - info["within"] - info["between"])
                    - info["fixed_gain"],
                    min(
                        0.0,
                        second.price
                        + second.solution.gap
                        - a.price
                        - info["lower_gain"],
                    ),
                    float(gap),
                ]
            ),
        )
    if max(errors) > 1.0e-9 or min(mixed, absent, doubles) < 1:
        raise ValueError((errors, mixed, absent, doubles))
    result = {
        "checks": size,
        "maximum": dict(
            zip(
                ("expanded", "dm", "dq", "identity", "improvement", "gap"),
                errors.tolist(),
                strict=True,
            )
        ),
        "empty": absent,
        "double_cases": doubles,
        "mix_cases": mixed,
        **examples(),
        "source": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (
                Path(__file__),
                Path(coupled.__file__),
                Path(pooled.__file__),
                Path(coupled.contracts.__file__),
                Path(certificate.__file__),
                Path(certificate.budget.__file__),
            )
        },
    }
    print(result)
    with (HERE / "coupled_v1.json").open("x") as f:
        print(json.dumps(result, sort_keys=True), file=f)


if __name__ == "__main__":
    check()
