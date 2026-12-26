"""Validate the closed-form contact and report every local maximum on the same mesh."""

from pathlib import Path
from hashlib import sha256
import json
import torch
import contract_table as tab
from contact_contract import deployment, coefficients, physical, contract
from abandonment import put_level
from quotes import boundary, Q0, DQ, GAMMA


def maximum(z):
    return float(z.detach().abs().max())


def derivatives(fn, u, t):
    h, g = fn(u, t)
    a, b = torch.autograd.grad(h.sum(), (u, t))
    return [w.detach() for w in (h, g, a, b, *tab.pair(h, g))]


def run():
    torch.set_num_threads(1)
    tables = deployment()
    tables["branch"] = coefficients("branch")
    anchor = tables["analytic"]
    left = tab.START
    grid = (
        torch.arange(0, tab.CELLS * 4 + 1, dtype=torch.float64) / (tab.DENSITY * 4)
        + left
    )
    patch = torch.linspace(-1 / 32, 1 / 32, 513, dtype=torch.float64)
    x = torch.cat([grid, patch, grid.new_tensor([-50.0, 200.0])])
    v, w = torch.meshgrid(
        x, torch.linspace(-1, 1, 41, dtype=torch.float64), indexing="ij"
    )
    v = v.contiguous().requires_grad_()
    w = w.contiguous().requires_grad_()
    exact = derivatives(physical, v, w)
    old = derivatives(tab.physical, v, w)
    assert exact[0].equal(old[0]) and exact[1].equal(old[1])
    outside = v != 0
    assert maximum((old[2] - exact[2])[outside]) < 1.0e-11
    contact = v == 0
    assert maximum(exact[2][contact] - 1) < 1e-12 and maximum(exact[3][contact]) < 1e-12
    y = torch.zeros(41, dtype=torch.float64, requires_grad=True)
    q = Q0 + DQ * torch.linspace(-1, 1, len(y), dtype=y.dtype)
    e, p, _, b = contract(y, q)
    assert b.equal(boundary(q))
    de = torch.autograd.grad(e.sum(), y, retain_graph=True)[0]
    dp = torch.autograd.grad(p.sum(), y)[0]
    assert maximum(de) == 0 and maximum(dp + GAMMA * put_level(b)[0]) < 1e-12
    sides = torch.tensor([-1e-8, 0.0, 1e-8], dtype=y.dtype, requires_grad=True)
    grad = torch.autograd.grad(sides.clamp_min(0).sum(), sides)[0]
    check = dict(
        clamp=grad.tolist(),
        legacy=maximum(old[2][contact] - 1),
        analytic=maximum(exact[2][contact] - 1),
        q=maximum(exact[3][contact]),
        du_outside=maximum((old[2] - exact[2])[outside]),
        dE=maximum(de),
        dP=maximum(dp + GAMMA * put_level(b)[0]),
    )
    rows = {}
    for name, pair in tables.items():
        a = v.detach().float().requires_grad_()
        c = w.detach().float().requires_grad_()
        pred = derivatives(lambda x, y: tab.fast(x, y, *pair), a, c)
        gap = pair[0] - anchor[0]
        touched = gap.abs().amax((1, 2)).nonzero().flatten().tolist()
        assert not (set(touched) - {39, 40})
        fields = ["H", "gain", "du", "dt", "first", "second"]
        err = {
            key: maximum(p - z) for key, p, z in zip(fields, pred, exact, strict=True)
        }
        edges = {
            key: maximum((p - z)[contact])
            for key, p, z in zip(fields, pred, exact, strict=True)
        }
        slopes = []
        for i in (39, 40):
            slopes.append([float(u) for u in pair[0][i, 0]])
        rows[name] = dict(
            hash=[tab.digest(u) for u in pair],
            differences=int((gap != 0).sum()),
            delta=maximum(gap),
            cells=touched,
            centered=slopes,
            errors=err,
            contact=edges,
        )
        if name != "legacy":
            assert max(err["first"], err["second"]) < 1e-6 and edges["du"] < 1e-6
    deps = [
        "contact_versions.py",
        "contact_contract.py",
        "abandonment.py",
        "amount_pair.py",
        "contract_table.py",
        "../quotes.py",
    ]
    return dict(
        source={f: sha256(Path(f).read_bytes()).hexdigest() for f in deps},
        version=str(torch.__version__),
        locations=v.numel(),
        check=check,
        rows=rows,
    )


if __name__ == "__main__":
    print(json.dumps(run(), separators=(",", ":"), allow_nan=False))
