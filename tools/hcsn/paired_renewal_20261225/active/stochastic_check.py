"""Independent first-passage integrals and bridge counts, with a physical price round trip."""

import math, json, sys
from pathlib import Path
import numpy as np
import torch
from scipy.special import log_ndtr, ndtr
from scipy.integrate import quad
from stochastic_clock import (
    MU,
    SIGMA,
    PERIOD,
    WARM,
    mean_max,
    speed,
    curvature,
    counts,
    encode,
    neuron,
    decode,
    decode_one,
    K,
    jacobian_bands,
)
from abandonment import velocity
from quotes import Q0, DQ
from relation_data import sha


def exact(s):
    if not s:
        return 0.0
    z = SIGMA * math.sqrt(s)

    def tail(x):
        return ndtr((MU * s - x) / z) + math.exp(
            2 * MU * x / SIGMA**2 + log_ndtr((-MU * s - x) / z)
        )

    a = quad(tail, 0, MU * s, epsabs=1e-12, epsrel=1e-12)[0]
    b = quad(tail, MU * s, np.inf, epsabs=1e-12, epsrel=1e-12)[0]
    return a + b


def bridge(rng, gap, h):
    if h == 0:
        return gap, np.zeros_like(gap)
    delta = MU * h + SIGMA * math.sqrt(h) * rng.standard_normal(gap.shape)
    maximum = (
        delta
        + np.sqrt(delta * delta + 2 * SIGMA**2 * h * rng.exponential(size=gap.shape))
    ) / 2
    # Each hit shifts the next threshold by PERIOD. Keep integer events, even above one.
    n = np.maximum(0, 1 + np.floor((maximum - gap) / PERIOD)).astype("int64")
    y = gap - delta + n * PERIOD
    assert y.min() > -1.0e-12
    return y, n


def simulate(h, n, seed):
    rng = np.random.default_rng(seed)

    def warm(shape):
        a = PERIOD * rng.random(shape)
        return bridge(rng, a, WARM)[0]

    base = PERIOD * rng.random(n) + rng.exponential(SIGMA**2 / (2 * MU), n)
    persistent = warm(n)
    rotating = warm((3, n))
    target = counts(torch.tensor(h))[0].numpy()
    rows = []
    total = WARM
    for i, t in enumerate(h):
        base, k = bridge(rng, base, t)
        persistent, l = bridge(rng, persistent, t)
        rotating, m = bridge(rng, rotating, t)
        rate = (exact(total + t) - exact(total)) / PERIOD if t else 0.0
        result = []
        for sample, ref in [(k, target[i, 0]), (m.mean(0), target[i, 1]), (l, rate)]:
            se = float(sample.std(ddof=1) / math.sqrt(n))
            avg = float(sample.mean())
            z = abs(avg - ref) / max(se, 1e-13)
            assert z < 6.5 and (t != 0 or (avg == 0 and abs(ref) < 1.0e-12))
            result.append([float(ref), avg, se, float(z)])
        total += t
        rows.append(
            dict(
                h=t,
                observed=result,
                stationary_multihit=int((k >= 2).sum()),
                max_count=int(max(k.max(), m.max(), l.max())),
            )
        )
        rotating[2] = rotating[1]
        rotating[1] = rotating[0]
        rotating[0] = warm(n)
    return dict(
        seed=seed,
        n=n,
        layout=["stationary", "three_ages", "persistent"],
        fields=["theory", "mean", "se", "absolute_z"],
        rows=rows,
    )


def derivatives():
    s = torch.logspace(-3, 2, 81).requires_grad_(True)
    g = mean_max(s)
    d = torch.autograd.grad(g.sum(), s, create_graph=True)[0]
    a = torch.autograd.grad(d.sum(), s)[0]
    v = torch.tensor([exact(float(t)) for t in s.detach()])
    vals = [
        float(t.detach().abs().max()) for t in [v - g, speed(s) - d, curvature(s) - a]
    ]
    assert max(vals) < 1e-10
    h = torch.rand(31) * 0.96 + 0.02
    jac = torch.autograd.functional.jacobian(lambda t: counts(t)[0][:, 1], h)
    b = jacobian_bands(h)
    j = torch.zeros_like(jac)
    for i in range(3):
        j.diagonal(-i).copy_(b[i:, i])
    e = float((j - jac).abs().max())
    assert e < 1e-10
    f = lambda t: decode(encode(t)[0], grad=True)[0]
    combined = torch.autograd.functional.jacobian(f, h)
    z = float((combined - torch.eye(len(h))).abs().max())
    assert z < 1e-9
    u = (torch.rand(5, 9) - 0.7) * 0.7
    q = 0.082 + 0.016 * torch.rand_like(u)

    def price(a, b):
        return neuron(a, b)[0]

    assert torch.autograd.gradcheck(
        price,
        (u.requires_grad_(), q.requires_grad_()),
        eps=1e-6,
        atol=5e-7,
        rtol=1e-5,
        fast_mode=True,
    )
    return dict(
        points=len(v),
        raw=vals,
        jacobian=e,
        wire=z,
        through_contract=True,
        forward=float(j.abs().sum(1).max()),
        inverse=float(torch.linalg.inv(j).abs().sum(1).max()),
    )


def sequences():
    u = (torch.rand(9, 4096) - 0.6) * 2
    q = Q0 + DQ * (torch.rand_like(u) * 2 - 1)
    h = velocity(u, q)
    h[0] = 0
    h[1] = 1
    h[2, ::2] = 0
    h[2, 1::2] = 1
    y, final = encode(h)
    rows = []
    for n in [1, 2, 3, 16, 127, 1024, 4096]:
        v = h[:, :n]
        out, state = encode(v)
        z, c = decode(out)
        target, _ = counts(v)
        error = [
            float(t.abs().max()) for t in [z - v, c - target[..., 1], out - y[:, :n]]
        ]
        assert max(error) < 1.0e-9
        rows.append(dict(n=n, errors=error))
    state = None
    blocks = []
    for block in h.split(317, dim=1):
        p, state = encode(block, state)
        blocks.append(p)
    assert torch.equal(final, state)
    split = float((y - torch.cat(blocks, dim=1)).abs().max())
    assert split < 1.0e-12
    t = h[:, :128]
    values, _ = counts(t)
    single = decode_one(values[..., 1])
    single_err = float((single - t).abs().max())
    assert single_err < 1.0e-11
    noise = (2 * torch.randint(2, t.shape) - 1) * 1.0e-6
    gain = float((decode_one(values[..., 1] + noise) - t).abs().max()) / 1.0e-6
    initial = float(speed(torch.tensor(WARM)))
    assert gain <= PERIOD / (2 * MU - initial) + 1.0e-8
    order = torch.tensor([[0.1, 0.9, 0.4], [0.9, 0.1, 0.4]])
    last = counts(order)[0][:, -1]
    assert last[0, 0] == last[1, 0] and abs(float(last[0, 1] - last[1, 1])) > 1.0e-4
    zero = torch.zeros_like(t)
    off = encode(zero)[0]
    assert off.std() < 1.0e-12
    return dict(
        lengths=rows,
        split=split,
        single=single_err,
        gain=gain,
        last=last.tolist(),
        price=[float(y.min()), float(y.max())],
    )


def run(out):
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    torch.manual_seed(6389)
    files = [
        "STOCHASTIC_PLAN.md",
        "stochastic_clock.py",
        "stochastic_check.py",
        "quote_inverse.py",
        "abandonment.py",
        "../quotes.py",
    ]
    fixed = dict(
        sources={k: sha(k) for k in files},
        torch=str(torch.__version__),
        K=K,
        speed0=float(speed(torch.tensor(WARM))),
    )
    fixed["derivatives"] = derivatives()
    print(fixed["derivatives"], flush=True)
    fixed["sequence"] = sequences()
    print(fixed["sequence"]["gain"], flush=True)
    schedule = [
        0.0,
        0.001,
        0.05,
        1.0,
        0.2,
        0.0,
        0.6,
        0.7,
        0.02,
        0.99,
        0.0,
        0.125,
        0.875,
        0.3,
        0.3,
        0.3,
        1.0,
        0.5,
    ]
    fixed["simulation"] = simulate(schedule, 131072, 31221)
    sample = fixed["simulation"]["rows"]
    fixed["maximum_z"] = max(v[3] for row in sample for v in row["observed"])
    print(fixed["maximum_z"], flush=True)
    out.write_text(json.dumps(fixed, allow_nan=False, indent=1) + "\n")


if __name__ == "__main__":
    run(Path(sys.argv[1]))
