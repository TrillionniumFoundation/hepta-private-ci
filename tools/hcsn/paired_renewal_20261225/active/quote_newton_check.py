"""Same model, same VJP. Count storage and paired costs for four implementations."""

from pathlib import Path
import json, sys
import torch
from quote_inverse import step, network, option, Replay
from quote_inverse_check import norm, count_saved
from quote_newton import contract_pair, steps, recover, adjoint, Newton
from relation_data import sha
from relation_results import read
from vocab_model import timer

N = [1, 4, 16, 64]
ARMS = ["standard", "bisect", "implicit", "explicit"]


def dense():
    s = torch.linspace(0, 2, 8193, requires_grad=True)
    r = option(s)
    d = torch.autograd.grad(r.sum(), s)[0]
    y, v = contract_pair(s.detach())
    diff = [norm(r - y), norm(d - v)]
    assert max(diff) < 1e-10, diff
    axis = torch.linspace(0, 1, 129)
    x = torch.cartesian_prod(axis, axis)[:, None, :]
    w = torch.cartesian_prod(*([torch.tensor([-40.0, 0.0, 40.0])] * 3))
    w = torch.cat([w, torch.randn(5, 3)])
    result = {}
    for n in N:
        errors = []
        for weights in w.split(4):
            a = x.expand(-1, len(weights), -1).clone().requires_grad_(True)
            b = weights.detach().requires_grad_(True)
            out = step(a, b, n)
            g = torch.randn_like(out)
            ga, gb = torch.autograd.grad(out, (a, b), g)
            z, r, d = recover(out.detach(), weights, n)
            p, q = adjoint(z, weights, n, g, r, d)
            e = [norm(z - a), norm(p - ga), norm(q - gb)]
            assert max(e) < 1.0e-9, e
            errors.append(e)
        result[n] = dict(
            iterations=steps(n), maximum=torch.tensor(errors).amax(0).tolist()
        )
        print("grid", n, result[n], flush=True)
    return dict(rate=diff, cases=len(x) * len(w) * len(N), grid=result)


def one(a, b, g, mode):
    fn = dict(
        standard=network,
        bisect=Replay.apply,
        implicit=lambda x, w: Newton.apply(x, w, False),
        explicit=lambda x, w: Newton.apply(x, w, True),
    )[mode]
    x = a.detach().requires_grad_(True)
    w = b.detach().requires_grad_(True)
    t = {}
    with timer(t, "forward"):
        y, s = count_saved(fn, x, w)
    with timer(t, "back"):
        u, v = torch.autograd.grad(y, (x, w), g)
    return [y.detach(), u, v], dict(times=t, storage=s)


def atomic(path, record):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, indent=1, allow_nan=False) + "\n")
    tmp.replace(path)


def run(out):
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    torch.manual_seed(76123)
    files = [
        "NEWTON_PLAN.md",
        "quote_newton.py",
        "quote_newton_check.py",
        "quote_inverse.py",
        "quote_inverse_check.py",
        "../quotes.py",
        "abandonment.py",
        "pair_clock.py",
    ]
    fixed = dict(sources={p: sha(p) for p in files}, torch=str(torch.__version__))
    data = read(out) if out.exists() else dict(fixed=fixed, dense=dense(), trials=[])
    assert data["fixed"] == fixed
    for n in N:
        for k in range(4):
            if any(t["depth"] == n and t["start"] == k for t in data["trials"]):
                continue
            torch.manual_seed(63149 + n * 111 + k)
            x = 0.01 + 0.98 * torch.rand(32, 16)
            w = torch.randn(n, 8, 3)
            g = torch.randn_like(x)
            values = {}
            info = {}
            for mode in ARMS[k:] + ARMS[:k]:
                values[mode], info[mode] = one(x, w, g, mode)
            for mode in ARMS:
                err = [
                    norm(t - u)
                    for t, u in zip(values[mode], values["standard"], strict=True)
                ]
                assert max(err) < 1e-9
                info[mode]["error"] = err
                if mode != "standard":
                    assert info[mode]["storage"] == dict(count=1, bytes=4096)
            data["trials"].append(dict(depth=n, start=k, arms=info))
            atomic(out, data)
            print(n, k, info["explicit"]["error"], flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
