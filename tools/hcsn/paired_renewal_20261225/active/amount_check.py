"""Contact singularity, paired messages, fixed precision and implicit derivatives."""

import json

import torch
from quotes import DQ, Q0, boundary

from abandonment import causal_inverse, quotes_to_coordinates, split_rate, transmit
from amount_pair import Inverse, decode, encode_amount, gain, jacobian, raw_coordinates


def err(a, b):
    return float((a - b).detach().abs().max())


def grids(k):
    distances = [
        -1.0,
        -0.3,
        -0.02,
        -0.001,
        0.0,
        0.0001,
        0.001,
        0.01,
        0.02,
        0.05,
        0.1,
        0.2,
        0.25,
        0.30,
    ]
    d = torch.tensor(distances, dtype=torch.float64)
    z = torch.stack((d, torch.full_like(d, Q0)), -1).requires_grad_()
    j = jacobian(z, k)
    s = torch.linalg.svdvals(j)
    assert bool((s[:, 1] > 0).all())
    return [
        dict(x=x, smax=float(v[0]), smin=float(v[1]), inverse=float(1 / v[1]))
        for x, v in zip(distances, s, strict=True)
    ]


def scope(k):
    gen = torch.Generator().manual_seed(8621)

    def rnd():
        return torch.rand(12, 96, 3, dtype=torch.float64, generator=gen)

    x = 0.02 + 0.22 * rnd()
    q = Q0 + DQ * 0.9 * (2 * rnd() - 1)
    z = encode_amount(x, q, k)
    msg, _ = transmit(z)
    y = quotes_to_coordinates(msg)
    v, _ = causal_inverse(y)
    xq, rejected = decode(v, k)
    assert (
        not bool(rejected.any())
        and err(xq[..., 0], x) < 1.0e-9
        and err(xq[..., 1], q) < 1.0e-9
    )
    rows = []
    for bits in [12, 16, 20, 24, 32]:
        quant = (msg * 2**bits).round() / 2**bits
        yy = quotes_to_coordinates(quant)
        rate, _ = causal_inverse(yy)
        rec, bad = decode(rate, k, project=True)
        _, raw = raw_coordinates(rate, k)
        rows.append(
            dict(
                bits=bits,
                invalid=int(bad.sum()),
                n=x.numel(),
                error_x=err(rec[..., 0], x),
                error_q=err(rec[..., 1], q),
                raw_error_b=err(raw, boundary(q)),
                rate=err(rate, z),
                ratio=err(rate, z) / err(yy, y),
            )
        )
        if bool(bad.any()):
            try:
                decode(rate, k)
            except ValueError:
                pass
            else:
                raise AssertionError("out of range")
    return dict(x=err(xq[..., 0], x), q=err(xq[..., 1], q), v=err(v, z), quant=rows)


def near(k):
    x = torch.linspace(-0.01, 0.01, 97, dtype=torch.float64)
    q = torch.linspace(0.081, 0.099, 37, dtype=torch.float64)
    x, q = torch.meshgrid(x, q, indexing="ij")
    rates = encode_amount(x, q, k)
    z, bad = decode(rates, k)
    assert not bool(bad.any())
    # 97 x 1 x 37 independent starts. No temporal pattern indicates q to the decoder.
    msg, _ = transmit(rates[:, None])
    rows = []
    for bits in [12, 16, 20, 24, 32]:
        approx = quotes_to_coordinates((msg * 2**bits).round() / 2**bits)
        v = causal_inverse(approx)[0][:, 0]
        p, out = decode(v, k, project=True)
        _, b = raw_coordinates(v, k)
        rows.append(
            dict(
                bits=bits,
                invalid=int(out.sum()),
                n=x.numel(),
                x=err(p[..., 0], x),
                q=err(p[..., 1], q),
                b_raw=err(b, boundary(q)),
            )
        )
    return dict(x=err(x, z[..., 0]), q=err(q, z[..., 1]), quant=rows)


def reverse(k):
    a = torch.tensor(
        [[-0.21, 0.084], [-0.01, 0.087], [0.031, 0.094], [0.18, 0.09]],
        dtype=torch.float64,
        requires_grad=True,
    )
    v = encode_amount(a[:, 0], a[:, 1], k)
    z = Inverse.apply(v, k)
    q = torch.arange(8, dtype=torch.float64).view_as(a)
    g = torch.autograd.grad((z * q).sum(), a)[0]
    if err(g, q) > 1.0e-8:
        raise ArithmeticError("identity")
    ok = torch.autograd.gradcheck(
        lambda t: Inverse.apply(t, k),
        v.detach().requires_grad_(),
        eps=3.0e-6,
        atol=1.0e-5,
        rtol=1.0e-4,
    )
    return dict(chain_error=err(g, q), gradcheck=ok)


def verify():
    torch.set_num_threads(1)
    report = {}
    c = torch.tensor([0.081, 0.09, 0.099], dtype=torch.float64)
    for k in (1, 8):
        y = encode_amount(torch.full_like(c, 1.0), c, k)
        assert torch.equal(y, torch.zeros_like(y))
        for u in (
            y,
            torch.ones_like(y),
            torch.full_like(y, float("nan")),
            torch.tensor([[0.98, 0.02]], dtype=torch.float64),
        ):
            try:
                decode(u, k)
            except ValueError:
                pass
            else:
                raise AssertionError("invalid pair")
        report[k] = dict(
            multipliers=gain(boundary(c), k).tolist(),
            jacobian=grids(k),
            stream=scope(k),
            contact=near(k),
            reverse=reverse(k),
        )
        print(
            "gain", k, report[k]["stream"]["x"], report[k]["contact"]["q"], flush=True
        )
    ordinary = split_rate(torch.zeros_like(c), c)
    assert err(ordinary, torch.full_like(ordinary, 0.5)) == 0.0
    return report


if __name__ == "__main__":
    from pathlib import Path

    Path("amount_check.json").write_text(
        json.dumps(verify(), indent=1, allow_nan=False) + "\n"
    )
