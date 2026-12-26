"""Independent directional and inverse-function checks for the physical layer and replay."""

import json, sys
from pathlib import Path
from time import process_time, perf_counter
import torch
from quote_inverse import (
    ev,
    invert_speed,
    invert_quotes,
    invert_order,
    send,
    receive,
    network,
    reconstruct,
    Replay,
    LO,
    HI,
)
from quotes import Q0, DQ, boundary
from pair_clock import analytic, deriv
from relation_data import sha
from vocab_model import timer


def norm(x):
    return float(x.detach().abs().max())


def jet(fn, x, d, c):
    x = x.detach().requires_grad_(True)
    f = fn(x)
    loss = (f * c).sum()
    grad = torch.autograd.grad(loss, x, create_graph=True)[0]
    second = torch.autograd.grad((grad * d).sum(), x)[0]
    return f.detach(), grad.detach(), second.detach()


def dtest(fn, x, name, scale=1.0, eps=2.0e-4):
    c = torch.randn_like(x)
    d = scale * torch.randn_like(x)
    val, g, h = jet(fn, x, d, c)
    step = eps
    with torch.no_grad():
        plus = fn(x + step * d)
        minus = fn(x - step * d)
        first = float(((plus - minus) * c).sum() / (2 * step))
        second = float(((plus + minus - 2 * val) * c).sum() / (step * step))
    a = float((g * d).sum())
    b = float((h * d).sum())
    err1 = abs(a - first) / max(1.0, abs(a))
    err2 = abs(b - second) / max(1.0, abs(b))
    assert err1 < 1e-4 and err2 < 0.005, (name, first, a, second, b)
    return dict(
        first=a, second=b, first_fd=first, second_fd=second, relative=[err1, err2]
    )


def differential():
    s = 0.12 + 0.76 * torch.rand(12, 2)
    z = LO + (HI - LO) * s
    p = analytic(*z.unbind(1))
    msg = send(z)
    r = z * z.new_tensor([0.5, 0.25])
    test = []
    for name, fn, x, scale in [
        ("speed", invert_speed, r, 0.1),
        ("price", invert_quotes, msg, 0.001),
        ("order", invert_order, p, 0.015),
        ("sender", send, z, 0.1),
        ("receiver", lambda a: receive(a)[0], msg, 0.0001),
        ("roundtrip", lambda a: receive(send(a))[0], z, 0.1),
    ]:
        test.append((name, dtest(fn, x, name, scale)))
    checks = {}
    for name, fn, x in [
        ("speed", lambda a: invert_speed(ev(a)), invert_speed(r)),
        ("quote", lambda a: invert_quotes(boundary(Q0 + DQ * a)), p),
        ("order", lambda a: invert_order(analytic(*a.unbind(-1))), z),
        ("wire", lambda a: receive(send(a))[0], z),
    ]:
        d, c = torch.randn_like(x), torch.randn_like(x)
        value, g, h = jet(fn, x, d, c)
        err = [norm(value - x), norm(g - c), norm(h)]
        assert max(err) < 1e-7, (name, err)
        checks[name] = err

    # Compare VJPs against the inverse-function theorem without differentiating the search.
    def jac(fn, x):
        u = x.detach().requires_grad_(True)
        y = fn(u)
        return torch.stack(
            [
                torch.autograd.grad(t.sum(), u, retain_graph=True)[0]
                for t in y.unbind(-1)
            ],
            1,
        )

    inv = jac(invert_order, p)
    assert norm(inv - torch.linalg.inv(deriv(z))) < 1e-8
    a = jac(send, z)
    b = jac(lambda m: receive(m)[0], msg)
    err = norm(b @ a - torch.eye(2))
    assert err < 1e-8
    return dict(
        n=len(z),
        directional=dict(test),
        identity=checks,
        derivative_inv_order=norm(inv - torch.linalg.inv(deriv(z))),
        wire_chain=err,
    )


def jvp_pair(x, w, v, dx, dw, physical):
    x = x.detach().requires_grad_(True)
    w = w.detach().requires_grad_(True)
    y = network(x, w, physical)
    loss = ((y.sin() + 0.17 * y.square()) * v).sum()
    gx, gw = torch.autograd.grad(loss, (x, w), create_graph=True)
    hx, hw = torch.autograd.grad((gx * dx).sum() + (gw * dw).sum(), (x, w))
    return [q.detach() for q in (y, gx, gw, hx, hw)]


def physical():
    rows = []
    for n in [1, 4, 16]:
        x = 0.10 + 0.80 * torch.rand(3, 8)
        w = torch.randn(n, 4, 3)
        v, dx, dw = torch.randn_like(x), torch.randn_like(x), torch.randn_like(w)
        t = {}
        with timer(t, "physical"):
            a = jvp_pair(x, w, v, dx, dw, True)
        with timer(t, "fused"):
            b = jvp_pair(x, w, v, dx, dw, False)
        err = [norm(u - q) for u, q in zip(a, b, strict=True)]
        rec = norm(reconstruct(a[0], w) - x)
        assert max(err + [rec]) < 1e-7
        rows.append(dict(depth=n, error=err, reverse=rec, clock=t))
        print("explicit", n, err, file=sys.stderr, flush=True)
    return rows


def count_saved(fn, x, w):
    ids = {w.untyped_storage().data_ptr(), x.untyped_storage().data_ptr()}
    saved = {}

    def record(a):
        storage = a.untyped_storage()
        if storage.data_ptr() not in ids:
            saved[storage.data_ptr()] = storage.nbytes()
        return a

    with torch.autograd.graph.saved_tensors_hooks(record, lambda a: a):
        y = fn(x, w)
    return y, dict(count=len(saved), bytes=sum(saved.values()))


def scaled(n):
    x = (0.01 + 0.98 * torch.rand(32, 16)).requires_grad_(True)
    w = torch.randn(n, 8, 3, requires_grad=True)
    v = torch.randn_like(x)
    out = []
    meta = {}
    for k, fn in [("auto", network), ("recompute", Replay.apply)]:
        clock = {}
        with timer(clock, "forward"):
            y, storage = count_saved(fn, x, w)
        with timer(clock, "back"):
            g = torch.autograd.grad(y, (x, w), v)
        out.append([y.detach(), g[0], g[1]])
        meta[k] = dict(storage=storage, cost=clock)
    delta = [norm(a - b) for a, b in zip(*out, strict=True)]
    y = out[0][0]
    rec = norm(reconstruct(y, w) - x)
    conserved = norm(y.sum(1) - x.sum(1))
    assert y.min() >= 0 and y.max() <= 1 and max(delta + [conserved, rec]) < 1e-9
    z = x[:3].detach().requires_grad_(True)
    f = network(z, w.detach())
    jac = torch.stack(
        [torch.autograd.grad(t.sum(), z, retain_graph=True)[0] for t in f.unbind(-1)], 1
    )
    gain = norm(jac.abs().sum(2))
    inv = norm(torch.linalg.inv(jac).abs().sum(2))
    assert gain <= (1 + 0.75 / n) ** n + 1e-10 and inv <= (1 - 0.75 / n) ** (-n) + 1e-10
    s = torch.linalg.svdvals(jac)
    return dict(
        depth=n,
        shapes=[list(x.shape), list(w.shape)],
        error=delta,
        reverse=rec,
        sum=conserved,
        inf=[gain, inv],
        spectral=[float(s.min()), float(s.max())],
        **meta,
    )


def negative():
    ok = []
    for key, fn, x in [
        ("speed", invert_speed, torch.tensor([[0.001, 0.1]])),
        ("price", invert_quotes, torch.tensor([[1.0, 3.0]])),
        ("pressure", invert_order, torch.tensor([[0.4, -0.5]])),
        ("pair", send, torch.tensor([[0.9, 0.2]])),
        ("nan", send, torch.tensor([[float("nan"), 0.2]])),
        ("shape", send, torch.tensor([[0.2]])),
    ]:
        try:
            fn(x)
        except ValueError:
            ok.append(key)
        else:
            raise AssertionError(key)
    return ok


def main(out):
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    torch.manual_seed(23477)
    files = [
        "quote_inverse.py",
        "quote_inverse_check.py",
        "REVERSIBLE_PLAN.md",
        "abandonment.py",
        "pair_clock.py",
        "../quotes.py",
    ]
    fixed = dict(sources={k: sha(k) for k in files}, torch=str(torch.__version__))
    t, c = perf_counter(), process_time()
    d = dict(**fixed, negative=negative(), differential=differential())
    print("derivatives passed", file=sys.stderr, flush=True)
    d["physical"] = physical()
    d["scaled"] = []
    for n in [1, 4, 16, 64]:
        d["scaled"].append(scaled(n))
        print(n, d["scaled"][-1]["error"], file=sys.stderr, flush=True)
    d["total"] = dict(wall=perf_counter() - t, cpu=process_time() - c)
    out.write_text(json.dumps(d, indent=1, allow_nan=False) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
