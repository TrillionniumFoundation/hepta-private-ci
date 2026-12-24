"""Delayed law derivatives, ordinary BP with flat-output pruning and weak-noise controls."""

import argparse
import math
import numpy as np
import torch
import roll_phase as phase
from roll_dither import DELAYS, issue, hold, value
from roll_decision import save


def writes(p, u, w, eps):
    n = u.numel()
    q = torch.full((1, n), p, dtype=torch.double, requires_grad=True)
    z = issue(q, u.reshape_as(q), eps[:, :4].expand(-1, -1, n), width=w)
    return q, z


def advance(z, eps, a, b):
    for k in range(a, b, 64):
        z = hold(z, eps[:, 4 + k : 4 + min(k + 64, b)].expand(z.shape[1], -1, z.shape[-1]))
    return z


def locked(z):
    b, u, v, _ = z
    return ((b >= 0.25) & (u >= 0.12) & (v >= 0.12)) | ((b <= -0.22) & (u <= 0.004) & (v <= 0.004))


def ordinary(w, p, eps, rng):
    # Once a sample is in a locked box, all its future plateau derivatives vanish exactly.
    n = 65536
    u = torch.rand(n, dtype=torch.double, generator=rng) * (1 + 2 * w) - w
    result = {}
    for k in DELAYS:
        with torch.no_grad():
            if len(u):
                _, z = writes(p, u, w, eps)
                z = advance(z, eps, 0, k)
                ids = z[0, 0].abs() < 0.2
                active = u[ids]
                u = u[~locked(z)[0]]
            else:
                active = u
        grads = np.zeros(n)
        if len(active):
            q, z = writes(p, active, w, eps)
            z = advance(z, eps, 0, k)
            grad = torch.autograd.grad(value(z).sum(), q)[0].numpy().reshape(-1)
            grads[: len(grad)] = grad
        result[str(k)] = dict(
            n=n,
            pending=len(u),
            active=len(active),
            nonzero=int(np.count_nonzero(grads)),
            mean=float(grads.mean()),
            median=float(np.median(grads)),
            maximum=float(np.abs(grads).max()),
            second=float(grads @ grads / n),
        )
    return result


@torch.no_grad()
def integrate(w, p, eps):
    # Shared midpoint mesh. Opposite shifts cancel the overlap in the two sums.
    n = 8192
    m = 16
    length = 1 + 2 * w
    h = length * m / n
    vals = torch.tensor([p - h, p, p + h, 1 - p], dtype=torch.double).view(4, 1).expand(4, n)
    u = (torch.arange(n, dtype=torch.double) + 0.5) * length / n - w
    u = u.expand_as(vals)
    z = issue(vals, u, eps[:, :4].expand(4, -1, n), width=w)
    edge = torch.full((1, 2), p, dtype=torch.double)
    ends = torch.tensor([[-w, 1 + w]], dtype=torch.double)
    t = issue(edge, ends, eps[:, :4].expand(1, -1, 2), width=w)
    at = 0
    out = {}
    for k in DELAYS:
        z = advance(z, eps, at, k)
        t = advance(t, eps, at, k)
        at = k
        item = {}
        for kind, obs, obs2 in (("plateau", value(z), value(t)), ("pressure", z[0], t[0])):
            a, b, c, d = obs.mean(1).tolist()
            est = (c - a) / (2 * h)
            f, g = obs2[0].tolist()
            weak = (f - g) / length
            item[kind] = dict(
                integral=b,
                quadrature=est,
                endpoint=weak,
                antithetic=0.5 * (1 + length * (b - d)),
                maximum=float(obs.max()),
            )
        out[str(k)] = item
    return out


def unstable(w):
    # Exact tangent recurrence at the separatrix. Renormalize to avoid FP64 overflow.
    def one(x):
        return phase.run(x[4].reshape(1, 1, 1), x[:4].reshape(4, 1, 1))[1].flatten()

    at = torch.cat(
        [
            phase.initial(torch.zeros(1, 1, dtype=torch.double)).flatten(),
            torch.zeros(1, dtype=torch.double),
        ]
    )
    assert torch.equal(one(at)[:3], at[:3])
    jac = torch.autograd.functional.jacobian(one, at).numpy()
    j = jac[:3, :3]
    step = jac[:3, 3]
    # The fourth state is the slow variable, decoupled at zero adaptation.
    assert not np.any(step)
    d = np.zeros(3)
    for _ in range(4):
        d = j @ d + (21 / w) * jac[:3, 4]
    at = 0
    log = 0.0
    result = {}
    for k in DELAYS:
        for _ in range(at, k):
            d = j @ d
            norm = np.linalg.norm(d, np.inf)
            log += math.log10(norm)
            d /= norm
        at = k
        predicted = math.log10(3.75 * abs(d[0])) + log
        expected = None
        if k <= 512:
            v = torch.full((1, 1), 0.5, dtype=torch.double)
            eps = v.new_zeros((1, 4 + k, 1))
            q, z = writes(0.5, v, w, eps)
            z = advance(z, eps, 0, k)
            actual = torch.autograd.grad(value(z).sum(), q)[0].item()
            expected = math.log10(abs(actual))
            assert abs(expected - predicted) < 1e-8
        result[str(k)] = dict(log10=predicted, bp_log10=expected)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("scale", type=int, choices=(8, 64, 512))
    i = p.parse_args().scale
    torch.set_num_threads(1)
    w = 1 / i
    rng = torch.Generator().manual_seed(137)
    eps = torch.rand((1, 4100, 1), dtype=torch.double, generator=rng) * 0.4 - 0.2
    data = dict(
        singular=unstable(w), ordinary=ordinary(w, 0.38, eps, rng), integral=integrate(w, 0.38, eps)
    )
    for k in map(str, DELAYS):
        print(
            i,
            k,
            data["ordinary"][k],
            data["integral"][k]["plateau"],
            data["singular"][k],
            flush=True,
        )
    save(f"dither_grad_{i}", data)
