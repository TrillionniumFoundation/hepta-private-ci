"""Compare normal-form derivatives to Torch and study actual analytic-price paths."""

import argparse
import json
from pathlib import Path
import numpy as np
import torch
import restart_wire as w
from restart_phase_box import run as critical


def tensors(g):
    def step(v):
        z, s = v
        _, p = w.channels(w.denormalize(z))
        y = w.boundary(g * p - 0.25 * s)
        c, _ = w.channels(y)
        return torch.stack([w.normalize(y), 0.875 * s + 0.125 * c])

    v = torch.zeros(2, dtype=torch.double)
    j = torch.func.jacrev
    A = j(step)(v).numpy()
    B = j(j(step))(v).numpy()
    C = j(j(j(step)))(v).numpy()
    e, q = np.linalg.eig(A)
    idx = np.argmax(e.imag)
    lam = e[idx]
    a = q[:, idx] / q[0, idx]
    u = np.linalg.inv(np.stack((a, a.conj()), axis=1))[0]
    pair = lambda x, y: np.einsum("ijk,j,k->i", B, x, y)
    f11 = np.linalg.solve(np.eye(2) - A, pair(a, a.conj()))
    f20 = np.linalg.solve(lam**2 * np.eye(2) - A, pair(a, a))
    cross = np.einsum("ijkl,j,k,l->i", C, a, a, a.conj())
    beta = lam.conjugate() * (u @ (cross * 0.5 + pair(a, f11) + 0.5 * pair(a.conj(), f20)))
    return dict(
        radial=beta.real, angular=beta.imag, real=lam.real, imag=lam.imag, matrix=A.tolist()
    )


OFFSETS = (
    -0.01,
    -0.001,
    -0.0002,
    0.0001,
    0.0002,
    0.0005,
    0.001,
    0.002,
    0.005,
    0.01,
    0.025,
    0.05,
    0.1,
    0.3,
    0.8,
)
NAMES = ("disabled", "no_recovery", "receiver", "clamped", "ordinary", "memory_low", "memory_high")


def stats(t, threshold=0.0):
    top, bottom = np.max(t), np.min(t)
    r = np.flatnonzero((t[1:] >= 0) & (t[:-1] < 0))
    if threshold > 0:
        # Excursions must reach both disjoint bands in order.
        idx = np.flatnonzero(abs(t) >= threshold)
        r = idx[1:][(t[idx[1:]] >= threshold) & (t[idx[:-1]] <= -threshold)]
    return dict(
        maximum=float(top),
        minimum=float(bottom),
        amplitude=float(0.5 * (top - bottom)),
        mean=float(t.mean()),
        crossings=len(r),
        period=float(np.diff(r).mean()) if len(r) > 1 else None,
    )


@torch.no_grad()
def test(g, n, window, threshold=0.0):
    gain = torch.tensor(
        [g + t for t in OFFSETS] + [0, g + 0.001, 0.24, 0.24, 0.24, 1.45, 1.45], dtype=torch.double
    )
    k = torch.full_like(gain, 0.25)
    k[-6] = 0
    k[-2:] = 0.05
    trace = np.empty((window, len(gain)))
    prev = torch.zeros_like(k)
    delay = torch.zeros_like(k)
    source = OFFSETS.index(0.001)
    for t in range(n):
        x = prev.clone()
        if t == 0:
            x += 0.04
            x[-5:-3] = 0.0
            x[-2:] = torch.tensor([-1.0, 1.0], dtype=x.dtype)
        else:
            x[-5] += 0.2 * (message[source] - w.scale()[0]) / w.scale()[1]
            x[-4] += 0.2 * (w.scale()[0] - w.scale()[0]) / w.scale()[1]
        message = w.boundary(x)
        call, put = w.channels(message)
        delay = 0.875 * delay + 0.125 * call
        prev = gain * put - k * delay
        if t >= n - window:
            trace[t - n + window] = w.normalize(message).numpy()
    assert np.isfinite(trace).all()
    rows = []
    for offset, col in zip(OFFSETS, trace.T):
        s = stats(col, threshold)
        s.update(offset=offset, ratio=s["amplitude"] ** 2 / offset if offset > 0 else None)
        rows.append(s)
    ctrls = {name: stats(t, threshold) for name, t in zip(NAMES, trace.T[len(OFFSETS) :])}
    return dict(steps=n, window=window, entries=rows, controls=ctrls)


if __name__ == "__main__":
    torch.set_num_threads(1)
    cli = argparse.ArgumentParser()
    cli.add_argument("--steps", type=int, default=180000)
    cli.add_argument("--window", type=int, default=12000)
    args = cli.parse_args()
    check = critical()["values"]
    g = check["critical"][0]
    obs = tensors(g)
    for r in ("radial", "angular", "real", "imag"):
        assert abs(obs[r] - check[r][0]) < 1e-9
    print(obs, flush=True)
    out = test(g, args.steps, args.window)
    out.update(critical=g, tensors=obs)
    for t in out["entries"]:
        print(t["offset"], t["amplitude"], t["period"], t["ratio"])
    print(out["controls"])
    Path("restart_phase.json").write_text(json.dumps(out, allow_nan=False, indent=2) + "\n")
