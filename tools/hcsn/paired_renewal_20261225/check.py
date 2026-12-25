"""External quadrature, discrete event counts, network BP and exact-edit controls."""

import json
import math

import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq
from scipy.special import ndtr
import torch
from torch.func import functional_call

from paired import (
    CURVE,
    CENTER,
    SCALE,
    RHO,
    PairedEncoder,
    prices,
    speed,
    propagate,
    decode,
)
from write import protected_edit


def norm(a):
    return float(a.detach().abs().max())


def pricing(table):
    # Independent boundary by cancellation of the growing ODE mode, not A7.
    sig, q, r, div, alpha, tax = 0.23, 0.09, 0.08, 0.02, 0.6, 0.27
    D = sig**2 / 2
    mu = r - div - D
    a = mu / sig**2
    eta = math.sqrt(a * a + r / D) - a
    gamma = eta + 2 * a
    w = math.sqrt(a * a + q / D)

    def hit(x):
        return sum(math.exp((k - a) * x) * ndtr(-x / sig - k * sig) for k in [w, -w])

    j = quad(lambda s: math.exp(-eta * s) * hit(s), 0, 10, epsabs=1e-14)[0]
    b = ((1 - tax) * q / eta + j) / (div / (eta - 1) + alpha * j)

    def exact(x):
        def integrand(s):
            g = div * b * math.exp(s) - (1 - tax) * q - (1 - alpha * b) * hit(s)
            return (math.exp(eta * (x - s)) - math.exp(-gamma * (x - s))) * g

        e = -quad(integrand, 0, x, epsabs=1e-14)[0] / (D * (eta + gamma))
        return e / b, 1 - (1 - hit(x)) ** 2

    root = brentq(lambda t: exact(t)[0] - exact(t)[1], 0.2, 0.3)
    x = torch.linspace(0, 0.3, 1201, requires_grad=True)
    ref = torch.tensor([exact(t) for t in x.tolist()])
    A, P = prices(x, table)
    error = norm(torch.stack((A, P), 1) - ref)
    v = speed((CENTER - x) / SCALE, table)
    dv = torch.autograd.grad(v.sum(), x)[0]
    assert abs(root - CURVE["onset"]) < 1e-11 and abs(b - CURVE["boundary"]) < 1e-12
    assert error < 1e-7 and dv.max() < 1e-12 and norm(dv[[0, -1]]) < 1e-12
    assert A[0] == 0 and P[0] == 1 and v[-1] == 0
    return dict(
        b=b,
        onset=root,
        points=len(x),
        max_price_error=error,
        max_speed_error=norm(v - (ref[:, 1] - ref[:, 0]).relu().square()),
        max_abs_slope_x=norm(dv),
    )


def counts():
    # Explicit deterministic threshold crossings for midpoint samples of initial phase.
    v = torch.tensor([0.0, 0.01, 0.35, 0.8, 1.0, 0.73, 0.91, 0.0, 0.012, 0.5, 1.0, 0.2])
    wire = propagate(v.reshape(1, -1, 1))[0][0]
    z = (1 + wire) / 2
    pulses = 2 * z - torch.cat([torch.full((1, 2), 0.5), z[:-1]])
    n = 200003
    phases = (np.arange(n) + 0.5) / n
    weights = np.stack([1 + k * RHO * np.cos(2 * np.pi * phases) for k in [1, -1]], -1)
    raw = []
    for delta in v.tolist():
        fired = phases + delta >= 1.0
        raw.append(weights[fired].sum(0) / n)
        phases = phases + delta - fired
    err = norm(torch.tensor(np.stack(raw)) - pulses)
    assert err < 4 / n
    return dict(
        particles_each=n,
        max_event_error=err,
        total_by_population=pulses.sum(0).tolist(),
    )


def gradients():
    torch.manual_seed(449)
    m = PairedEncoder(3, 3, 2).double()
    x = torch.randn(2, 9, 3, requires_grad=True)
    params = dict(m.named_parameters())
    upstream = torch.randn(2, 2)
    inputs = (x, *params.values())

    def fn(x0, *args):
        return (functional_call(m, dict(zip(params, args)), x0) * upstream).sum()

    ref = torch.autograd.grad(fn(*inputs), inputs)
    errors = []
    with torch.no_grad():
        for k, par in enumerate(inputs):
            for index, value in enumerate(par.flatten()):
                a, b = par.clone(), par.clone()
                a.flatten()[index] += 1e-6
                b.flatten()[index] -= 1e-6
                diff = (
                    fn(*inputs[:k], a, *inputs[k + 1 :])
                    - fn(*inputs[:k], b, *inputs[k + 1 :])
                ) / 2e-6
                errors.append(float(abs(diff - ref[k].flatten()[index])))
    y, _ = m.stream(x)
    first, state = m.stream(x[:, :3])
    second, _ = m.stream(x[:, 3:], state)
    whole = torch.cat((first, second), 1)
    actual = torch.autograd.grad((m.head(whole.mean(1)) * upstream).sum(), inputs)
    grad_error = max(norm(a - b) for a, b in zip(ref, actual))
    assert grad_error < 1e-10 and max(errors) < 2e-7 and norm(y - whole) < 1e-12
    assert all(norm(t) > 1e-6 for t in ref)
    return dict(
        coordinates=len(errors),
        fd_max=max(errors),
        chunk_max=norm(y - whole),
        chunk_gradient=grad_error,
        input_gradient=norm(ref[0]),
    )


def edits(table):
    torch.manual_seed(791)
    keys, anchors = torch.randn(2, 3, 14), torch.randn(5, 14)
    w, target = 0.035 * torch.randn(14, 3), 0.035 * torch.randn(14, 3)
    wire = propagate(speed(keys @ target, table))[0]
    new = protected_edit(w, keys, wire, anchors, table)
    replay = norm(propagate(speed(keys @ new, table))[0] - wire)
    keep = norm(anchors @ (new - w))
    assert max(replay, keep) < 1e-11
    neg = []
    bad = wire.clone()
    bad[..., 0] += 0.02
    bad[..., 3] -= 0.02
    for y, a in [
        (bad, anchors),
        (wire, torch.eye(14)),
        (torch.ones_like(wire), anchors),
    ]:
        try:
            protected_edit(w, keys, y, a, table)
        except ValueError as e:
            neg.append(str(e))
        else:
            raise AssertionError("unreachable write accepted")
    assert neg == [
        "inconsistent phase contrast",
        "unreachable shared weights",
        "interior target required",
    ]
    return dict(target_error=replay, anchor_error=keep, rejections=neg)


def long_stream():
    torch.manual_seed(724)
    v = 0.05 + 0.90 * torch.rand(1, 8192, 4)
    y = propagate(v)[0]
    err = norm(decode(y) - v)
    rounded = (y * 2048).round() / 2048
    delta = norm(decode(rounded) - v)
    assert err < 1e-12 and delta < 1.5 / 4096 + 1e-12
    return dict(steps=v.size(1), decode_max=err, quantized_max=delta, bound=1.5 / 4096)


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    tab = torch.tensor(CURVE["pieces"])
    print(
        json.dumps(
            dict(
                pricing=pricing(tab),
                counts=counts(),
                gradients=gradients(),
                edits=edits(tab),
                stream=long_stream(),
            ),
            indent=2,
            allow_nan=False,
        )
    )
