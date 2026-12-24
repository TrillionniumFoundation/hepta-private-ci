"""Linear-length reverse pass for the discounted, centered and projected population flow."""

import json
from dataclasses import dataclass
from functools import lru_cache
import time

import numpy as np
import torch

from longflow import Flow
from spectrum import WINDOW, Modes


@lru_cache(6)
def reference(n, reduced):
    a = Flow("discount", reduced, 12)
    rows = []
    for i in range(n):
        rows.append(a.step(0.0)[3:5])
        a.b = 0.0
        a.starts[-1] = 0.2
    return np.array(rows)


def axes(m):
    # Components weighted by survival, h=8C+6(P-S), and clock-time decay.
    return (
        np.r_[m.lam, m.lam + m.rate, m.rate - m.growth],
        np.r_[np.ones_like(m.lam), np.zeros_like(m.lam), 0.0],
        np.r_[6 * (m.put - 1), 8 * m.call, 8.0],
    )


@dataclass
class Tape:
    drive: np.ndarray
    boundary: np.ndarray
    fire: np.ndarray
    theta: np.ndarray
    slope: np.ndarray
    reduced: bool


def forward(d, reduced=True):
    d = np.asarray(d)
    n = len(d)
    if d.ndim != 1 or not n or not np.isfinite(d).all():
        raise ValueError("one finite trajectory")
    rest = reference(n, reduced)
    f = Flow("center", reduced, 12)
    if np.iscomplexobj(d):
        # Complex perturbation of the original balance equations for independent checking.
        for key in ["q", "ages", "weights", "starts", "prev", "stock", "marked"]:
            setattr(f, key, getattr(f, key).astype(complex))
        f.growing = f.b = 0j
    lam, s, h = axes(f.m)
    b, j, theta = np.zeros((3, n + 1), dtype=np.result_type(d, float))
    slope = np.zeros((n + 1, 2), dtype=b.dtype)
    for t in range(1, n + 1):
        dt = 0.1 * (1 + 0.7 * np.tanh(d[t - 1] + 4 * f.b))
        theta[t] = theta[t - 1] + dt
        if reduced and t > WINDOW:
            prior = np.r_[f.stock, f.marked, f.growing]
            change = -lam * prior * np.exp(-lam * dt)
            slope[t] = s @ change, h @ change
        b[t], j[t] = f.step(d[t - 1], rest[t - 1])[:2]
    if f.error > 1e-9 or not np.isfinite(b).all():
        raise ArithmeticError("invalid ledger")
    return Tape(d, b, j, theta, slope, reduced)


def young(m, u, x):
    a, c, p = m.op.fields(u, x).T
    return np.stack((a, 8 * np.exp(-m.rate * u) * c + 6 * (p - a)), axis=1)


def injected(m, u, x, mass):
    v, pole = m.start(u, x)
    v = v * (mass / v.sum())
    discount = np.exp(-m.rate * u)
    return np.r_[v, discount * v, discount * pole]


def vjp(tape, db, dj=None):
    n = len(tape.drive)
    db = np.asarray(db, dtype=float)
    vector = db.ndim == 1
    if db.ndim not in (1, 2) or db.shape[0] != n or (dj is not None and np.shape(dj) != db.shape):
        raise ValueError("cotangent shape")
    m = Modes(12)
    lam, ms, mh = axes(m)
    cols = 1 if vector else db.shape[1]
    carry = np.zeros((len(lam), cols))
    b, theta = tape.boundary, tape.theta
    gb = np.zeros((n + 1, cols))
    gb[1:] = db.reshape(n, cols)
    gj = np.zeros_like(gb)
    if dj is not None:
        gj[1:] = np.reshape(dj, (n, cols))
    gt = np.zeros_like(gb)
    gw = np.zeros(n)
    gw[0] = 1
    if n > 3:
        gw[3:] = tape.fire[1 : n - 2]
    out = np.empty((n, cols))
    step = 1e-20
    for t in range(n, 0, -1):
        f = gj[t]
        g = gb[t] * 0.08775 * (1 - ((b[t] - 0.35 * b[t - 1]) / 0.08775) ** 2)
        gj[max(0, t - 2) : t] -= f
        lo = max(0, t - WINDOW) if tape.reduced else 0
        s = np.arange(lo, t)
        w = gw[s]
        u = theta[t] - theta[s]
        x = 0.2 - b[s]
        # Complex steps are local derivatives of two analytic fields, not perturbations
        # of entire input paths. The reverse sweep handles all time dependencies.
        U = young(m, u + 1j * step, x)
        X = young(m, u, x + 1j * step)
        a = np.array([-f, g])
        dw = U.real @ a
        du = (U.imag @ a) * (w[:, None] / step)
        dx = (X.imag @ a) * (w[:, None] / step)
        gt[t] += tape.slope[t] @ a
        if tape.reduced and t >= WINDOW:
            # Injection at this frame affects strictly later observations. Its
            # origin moves with theta[t], distinct from the release at theta[s].
            R = injected(m, u[0] + 1j * step, x[0], U[0, 0])
            Q = injected(m, u[0], x[0] + 1j * step, X[0, 0])
            dw[0] += R.real @ carry
            du[0] += w[0] * (R.imag @ carry) / step
            dx[0] += w[0] * (Q.imag @ carry) / step
            gt[t] += w[0] * ((lam * R.real) @ carry)
        gt[t] += du.sum(0)
        gt[lo:t] -= du
        gb[lo:t] -= dx
        first = max(3, lo)
        if t > first:
            gj[first - 2 : t - 2] += dw[first - lo :]
        if tape.reduced:
            carry = (carry + g * mh[:, None] - f * ms[:, None]) * np.exp(
                -lam[:, None] * (theta[t] - theta[t - 1])
            )
        v = np.tanh(tape.drive[t - 1] + 4 * b[t - 1])
        out[t - 1] = 0.07 * (1 - v * v) * gt[t]
        gt[t - 1] += gt[t]
        gb[t - 1] += 0.35 * gb[t] + 4 * out[t - 1]
    if not np.isfinite(out).all():
        raise ArithmeticError("invalid adjoint")
    return out[:, 0] if vector else out


class Population(torch.autograd.Function):
    @staticmethod
    def forward(ctx, drive):
        if drive.ndim != 1 or drive.device.type != "cpu" or drive.dtype != torch.float64:
            raise ValueError("single CPU FP64 stream required")
        t = forward(drive.detach().numpy().copy())
        ctx.tape = t
        return torch.from_numpy(t.boundary[1:].copy()), torch.from_numpy(t.fire[1:].copy())

    @staticmethod
    @torch.autograd.function.once_differentiable
    def backward(ctx, db, dj):
        return torch.from_numpy(vjp(ctx.tape, db.numpy(), dj.numpy()))


def check(n):
    rng = np.random.default_rng(371 + n)
    d = rng.standard_normal(n) * 0.7
    db, dj = rng.standard_normal((2, n)) / np.sqrt(n)
    axis = rng.standard_normal(n)
    axis[0] = 3.0
    axis[-1] = -2.0
    exact = forward(d + 1j * 1e-20 * axis)
    target = float((exact.boundary[1:].imag @ db + exact.fire[1:].imag @ dj) / 1e-20)
    x = torch.tensor(d, requires_grad=True)
    y, z = Population.apply(x)
    ((y @ torch.tensor(db)) + (z @ torch.tensor(dj))).backward()
    grad = x.grad.numpy()
    diff = abs(grad @ axis - target)
    full = forward(d, False)
    base = vjp(full, db, dj)
    error = abs(grad - base).max()
    if diff > 1e-10 or error > 1e-9:
        raise ArithmeticError((n, diff, error))
    return dict(n=n, target=target, error=float(diff), versus_full=float(error))


def large(n=4096):
    d = np.random.default_rng(7331).normal(0, 0.6, n)
    reference(n, True)
    t0 = time.process_time()
    tape = forward(d)
    t1 = time.process_time()
    cot = np.zeros(n)
    cot[-1] = 1
    g = vjp(tape, cot)
    t2 = time.process_time()
    segments = []
    for k in (1, 8, 64, 160, 512, 1024, 2048, n):
        a = g[: -k + 1] if k > 1 else g
        segments.append(dict(min_distance=k - 1, point=float(a[-1]), norm=float(np.linalg.norm(a))))
    row = []
    for start, end in [(0, 1), (0, n // 2), (n // 2, n - 160), (n - 160, n), (0, n)]:
        direction = np.zeros(n)
        direction[start:end] = np.sign(g[start:end])
        z = forward(d + 1j * 1e-20 * direction)
        target = float(z.boundary[-1].imag / 1e-20)
        got = float(g @ direction)
        rel = abs(got - target) / max(abs(target), 1e-30)
        row.append(dict(lo=start, hi=end, computed=got, observed=target, relative=rel))
        if rel > 1e-5:
            raise ArithmeticError(row)
    return dict(length=n, forward=t1 - t0, backward=t2 - t1, segments=segments, tests=row)


if __name__ == "__main__":
    torch.set_num_threads(1)
    print(
        json.dumps(
            dict(near=[check(n) for n in (8, 159, 160, 161, 162, 192, 320, 512)], long=large()),
            indent=2,
            allow_nan=False,
        )
    )
