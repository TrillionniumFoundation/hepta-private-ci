"""Cross-check the readable streaming HCSN against raw contracts and the fused kernel."""

import json
from pathlib import Path
import sys
import tempfile

import numpy as np
import torch

from contracts import Killed, Strip, physical, differences
from hepta_flow import BoundaryFlow, HeptaContinuousSpiking, split_channels, Window


def check_fields():
    flow = BoundaryFlow(dtype=torch.double, whiten=False)
    i = torch.arange(9, 368, 7)
    j = torch.arange(45, 150, 3)
    grid = flow.grid[i[:, None], j]
    age = i.numpy()[:, None] / 256
    distance = 0.05 + j.numpy() / 640
    worst = np.zeros(3)
    for lam in [0.001, 0.04, 0.1]:
        for rho in [0.823, 0.84, 0.854]:
            op = Killed()
            op.c = Strip(physical(lam, rho))
            code = torch.tensor(differences(lam, rho), dtype=torch.double)
            for bank, truth in ((grid, op.moments(age, distance)), (flow.rest, op.moments(0, 0.2))):
                observed = torch.stack(split_channels(bank, code), -1).numpy()
                worst = np.maximum(worst, np.abs(observed - truth).reshape(-1, 3).max(0))
    assert worst.max() < 1e-10
    return worst.tolist()


def maximum(a, b):
    return float((a - b).detach().abs().max())


def test_stream(dtype):
    torch.manual_seed(303)
    net = HeptaContinuousSpiking(13, 4, 11, 3, dtype=dtype)
    with torch.no_grad():
        net.contract_logit.normal_(std=1.6)
    x = torch.randn(7, 8, 13, dtype=dtype, requires_grad=True)
    api = net.stream(x)
    full = net(x)
    out = []
    states = None
    for chunk in x.split([1, 2, 2, 3], 1):
        rows = net.stream(chunk, states)
        states = tuple(r.state for r in rows)
        out.append(rows)
    worst = max(
        maximum(field, torch.cat([s[i][k] for s in out], 1))
        for i, layer in enumerate(api)
        for k, field in enumerate(layer[:-1])
    )
    tail = net.head(torch.cat([s[-1].message for s in out], 1).flatten(1))
    score = maximum(tail, full)
    arg = (x, *net.parameters())
    v = torch.randn_like(full)
    left = torch.autograd.grad((v * full).sum(), arg)
    right = torch.autograd.grad((v * tail).sum(), arg)
    grads = [
        float((a - b).norm() / a.norm().clamp_min(1e-12)) for a, b in zip(left, right, strict=True)
    ]
    assert all(float(a.norm()) > 0 for a in left)
    altered = x.detach().clone()
    altered[:, 4:] += 1
    with torch.no_grad():
        after = net.stream(altered)
        for r, s in zip(api, after, strict=True):
            torch.testing.assert_close(r.message[:, :4], s.message[:, :4], rtol=0, atol=0)
    tol = 2e-4 if dtype == torch.float else 1e-10
    assert max(worst, score, max(grads)) < tol, (dtype, worst, score, grads)
    mass = 0.0
    for trace in api:
        burst = trace.first_passage
        prior = torch.nn.functional.pad(burst, (0, 0, 2, 0))
        expected = prior[:, :8] + prior[:, 1:9] + prior[:, 2:10]
        mass = max(mass, maximum(trace.active + expected, torch.ones_like(expected)))
        assert float(burst.detach().min()) > -1e-5
    assert mass < tol
    other = HeptaContinuousSpiking(13, 4, 11, 3, dtype=dtype)
    other.load_state_dict(net.state_dict())
    torch.testing.assert_close(other(x), full, rtol=0, atol=0)
    for invalid in [
        lambda: net.stream(x[:, :1], states),
        lambda: net.stream(x, states[:2]),
        lambda: net.stream(x, (Window(), states[1], states[2])),
        lambda: net(x[:, :7]),
        lambda: net.flow(x, torch.zeros(2, 2, dtype=dtype)),
        lambda: net.flow(x.to(torch.float16)),
    ]:
        try:
            invalid()
        except ValueError:
            continue
        raise AssertionError("invalid call accepted")
    return dict(stream_max=worst, score=score, gradient=max(grads), mass=mass)


def compare(mod, dtype):
    torch.manual_seed(1978)
    net = HeptaContinuousSpiking(8, 10, dtype=dtype)
    with torch.no_grad():
        net.contract_logit.normal_(std=2.0)
    native = mod.Learnable(8).to(dtype)
    native.blocks.load_state_dict(net.blocks.state_dict())
    native.head.load_state_dict(net.head.state_dict())
    with torch.no_grad():
        native.contract_logit.copy_(net.contract_logit)
    x = torch.randn(8, 8, 8, dtype=dtype, requires_grad=True)
    a, b = net(x), native(x)
    v = torch.randn_like(a)

    def vjp(t, m):
        args = (x, m.contract_logit, *m.blocks.parameters(), *m.head.parameters())
        return torch.autograd.grad((v * t).sum(), args)

    diffs = [
        float((p - q).norm() / q.norm().clamp_min(1e-12))
        for p, q in zip(vjp(a, net), vjp(b, native), strict=True)
    ]
    score = maximum(a, b)
    assert max(score, *diffs) < (3e-3 if dtype == torch.float else 1e-9), (score, diffs)
    return dict(score=score, relative_vjp=diffs)


def main():
    torch.set_num_threads(1)
    torch.manual_seed(691)
    cell = BoundaryFlow(dtype=torch.double, whiten=False)
    d = torch.randn(1, 8, 2, dtype=torch.double, requires_grad=True)
    z = torch.randn(2, 2, dtype=torch.double, requires_grad=True)

    def trace(d, z):
        t = cell(d, z)
        return t.boundary, t.call, t.put, t.first_passage

    assert torch.autograd.gradcheck(trace, (d, z), eps=1e-5, rtol=1e-5, atol=1e-8)
    report = dict(
        fields=check_fields(), stream={str(q): test_stream(q) for q in [torch.double, torch.float]}
    )
    if "--native" in sys.argv:
        from contract_package import build_chart

        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "flow_native.py"
            p.write_text(build_chart())
            sys.path.insert(0, folder)
            try:
                import flow_native

                report["native"] = {
                    str(q): compare(flow_native, q) for q in [torch.double, torch.float]
                }
            finally:
                sys.path.pop(0)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
