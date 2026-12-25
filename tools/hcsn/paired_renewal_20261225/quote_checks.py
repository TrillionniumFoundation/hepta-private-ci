"""Independent pricing reference, quotient derivative and complete-network tests."""

import json
from pathlib import Path
import sys
import math

import mpmath as mp
import torch

from deploy import restore
from paired import PairedEncoder
from pricing import oracle
from quotes import (
    Q0,
    DQ,
    B0,
    BPRIME,
    ETA,
    GAMMA,
    D,
    ALPHA,
    C,
    TAX,
    DELTA,
    A,
    SIGMA,
    QuotedNetwork,
    boundary,
    fields,
    step_block,
    recover,
    velocity,
)
from sensors import data


def reference(q, x):
    p = list(map(mp.mpf, [".08", ".02", ".6", ".27", ".09", "1", ".23"]))
    b, e, f, g, _ = oracle(p + [q - p[0], mp.mpf(1), x])
    return b, e / b, g * (2 - g), g


def prices():
    mp.mp.dps = 70
    rows = []
    err = []
    for r in [".081", ".082", ".085", ".089", ".09", ".091", ".094", ".098", ".099"]:
        qr = mp.mpf(r)
        q = torch.tensor(float(qr), requires_grad=True)
        b = boundary(q)
        (db,) = torch.autograd.grad(b, q)
        dref = mp.diff(lambda rate: reference(rate, mp.mpf(".12"))[0], qr)
        rows.append([float(qr), b.item(), db.item(), float(abs(db.item() - dref))])
        for s in [
            "0",
            "1e-10",
            "1e-6",
            ".001",
            ".02",
            ".121",
            ".18",
            ".28",
            ".35",
            ".5",
        ]:
            x = torch.tensor(float(s))
            ref = reference(qr, mp.mpf(s))
            vals = (b, *fields(q, x, b))
            err.append([float(abs(a.item() - e)) for a, e in zip(vals, ref)])
    cap = 0.5
    upper = 1.135
    margin = C * (1 - TAX) - 0.009 - DELTA * upper * math.exp(cap)
    mincall = (
        margin
        * (math.expm1(ETA * cap) / ETA + math.expm1(-GAMMA * cap) / GAMMA)
        / (D * (ETA + GAMMA) * upper)
    )

    def normal(x):
        return math.erfc(-x / math.sqrt(2)) / 2

    F = normal(-cap / SIGMA - A * SIGMA) + math.exp(-2 * A * cap) * normal(
        -cap / SIGMA + A * SIGMA
    )
    if not (mincall > 2 * F and rows[-1][1] < upper and ALPHA * upper < 1):
        raise ValueError("upper clamp")
    if max(max(e) for e in err) > 3e-11 or max(r[3] for r in rows) > 3e-10:
        raise ValueError("oracle discrepancy")
    q = torch.linspace(Q0 - DQ, Q0 + DQ, 161, requires_grad=True)
    b = boundary(q)
    (slope,) = torch.autograd.grad(b.sum(), q)
    return dict(
        rows=rows,
        points=len(err),
        max_absolute=[max(c) for c in zip(*err)],
        min_db=float(slope.min()),
        max_db=float(slope.max()),
        call_lower_at_cap=mincall,
        put_upper_at_cap=2 * F,
        b0=B0,
        bprime=BPRIME,
    )


def gradients():
    torch.manual_seed(7621)
    n = QuotedNetwork(PairedEncoder(3, 3, 2).double())
    x = (0.3 * torch.randn(2, 6, 3)).requires_grad_()
    cov = torch.randn(2, 2)

    def loss():
        return (n(x) * cov).sum()

    variables = [x, *n.parameters()]
    grads = torch.autograd.grad(loss(), variables)
    errors = []
    with torch.no_grad():
        for t, g in zip(variables, grads, strict=True):
            for i in range(t.numel()):
                r = t.view(-1)
                old = r[i].item()
                r[i] = old + 1e-5
                plus = loss()
                r[i] = old - 1e-5
                minus = loss()
                r[i] = old
                fd = (plus - minus) / 2e-5
                errors.append(float(abs(fd - g.flatten()[i]) / (1 + abs(fd))))
    w, _ = n.stream(x)
    first, state = n.stream(x[:, :2])
    last, _ = n.stream(x[:, 2:], state)
    cat = torch.cat([first, last], 1)
    grad = torch.autograd.grad((n.head(cat.mean(1)) * cov).sum(), variables)
    graderr = max(float((g - a).abs().max()) for g, a in zip(grads, grad))
    chunk = float((cat - w).detach().abs().max())
    u = torch.randn(6, 48, 8)
    bs, _, v = step_block(u)
    reconstructed = recover(bs)
    inv = float((reconstructed - v).abs().max())
    q = torch.tensor([0.081, 0.09, 0.099], requires_grad=True)
    f = velocity(torch.zeros_like(q), q)
    (slope,) = torch.autograd.grad(f.sum(), q)
    if max(errors) > 2e-6 or max(chunk, graderr, inv) > 2e-10:
        raise ValueError("flow")
    return dict(
        coordinates=len(errors),
        scaled_fd=max(errors),
        input_absolute=float(grads[0].abs().max()),
        chunks=chunk,
        chunk_gradients=graderr,
        decode_elements=v.numel(),
        decode_max=inv,
        speed_at_zero=f.tolist(),
        partial_q_at_zero=slope.tolist(),
    )


@torch.no_grad()
def stress(raw):
    x, y = data("cpu", raw)[2]
    net = restore().double()
    x = x.double()
    base = net(x)
    predictions = base.argmax(1)
    out = dict(windows=len(y), original=int((predictions == y).sum()))
    for key, flag in [("quotes_only", False), ("feedback", True)]:
        quoted = QuotedNetwork(net, flag)
        scores = torch.cat([quoted(t) for t in x.split(512)])
        changed = scores.argmax(1)
        if not torch.isfinite(scores).all():
            raise ValueError("scores")
        out[key] = dict(
            correct=int((changed == y).sum()),
            changed=int((predictions != changed).sum()),
            repaired=int(((changed == y) & (predictions != y)).sum()),
            broken=int(((changed != y) & (predictions == y)).sum()),
            max_logit=float((scores - base).abs().max()),
        )
    return out


if __name__ == "__main__":
    torch.set_num_threads(1)
    original = torch.get_default_dtype()
    torch.set_default_dtype(torch.float64)
    a = prices()
    b = gradients()
    torch.set_default_dtype(original)
    c = stress(Path(sys.argv[1]).read_bytes())
    print(json.dumps(dict(pricing=a, gradient=b, har=c), allow_nan=False, indent=2))
