"""Disentangle node mismatch from off-node error and the prior analytic contact slope issue."""

import json, sys, torch
from shd_reversible import inputs
from hit_label import table, exact, lookup
from renewal_speech import axes, motion, sequence, sources, priced
from renewal_join import nodes, eval_pair, expanded, joined
from contract_table import START, END, DENSITY, CELLS
from abandonment import rate


def edges(fun, n, dtype):
    out = []
    for k in (0.0, 1.0):
        t = torch.full((n,), k, dtype=dtype, requires_grad=True)
        h = fun(t)
        r = rate(h)
        dh = torch.autograd.grad(h.sum(), t, retain_graph=True)[0]
        dr = torch.autograd.grad(r.sum(), t)[0]
        out.append(torch.stack([h.detach(), dh * DENSITY, r.detach(), dr * DENSITY]))
    jump = (out[1][:, :-1] - out[0][:, 1:]).abs()
    return dict(
        maximum=jump.amax(1).tolist(),
        count=(jump != 0).sum(1).tolist(),
        rate_max_at=1 + int(jump[2].argmax()),
    )


def grid(co, data):
    report = {}
    for dtype in [torch.float64, torch.float32]:
        a, b, w, k = co.to(dtype).unbind(-1)
        z = data.to(dtype)
        old = edges(lambda t: a + t * (b + t * (w + t * k)), CELLS, dtype)
        alt = edges(lambda t: expanded(t, z[:-1], z[1:]), CELLS, dtype)
        new = edges(lambda t: eval_pair(t, z[:-1], z[1:]), CELLS, dtype)
        assert new["count"] == [0] * 4
        report[str(dtype)] = dict(old=old, expanded=alt, new=new)
    u = torch.linspace(
        START, END, CELLS * 128 + 1, dtype=torch.double, requires_grad=True
    )
    A = exact(u)
    d = torch.autograd.grad(A.sum(), u)[0]
    sample = {}
    for name, h in (("old", table(u, co)), ("new", joined(u, data))):
        derivative = torch.autograd.grad(h.sum(), u)[0]
        sample[name] = dict(
            rate=float((A - h).detach().abs().max()),
            grad=float((d - derivative).abs().max()),
            lowest_derivative=float(derivative.min()),
        )
    return dict(joins=report, uniform=sample)


def run(path):
    torch.set_num_threads(1)
    data = nodes()
    co = lookup().double()
    out = grid(co, data)
    all_data = inputs(path)
    z = torch.cat([s[0] @ axes(*all_data[0], "pca") for s in all_data])[::1111][
        :6
    ].requires_grad_()
    v = torch.randn(
        z.shape, generator=torch.Generator().manual_seed(911), dtype=z.dtype
    )
    g = (0.75 * z.detach() - START) * DENSITY
    direction = 0.75 * v * DENSITY
    near = (g - g.round()).abs() <= direction.abs() * 2e-5
    assert int(near.sum()) == 1
    j = int(g[near].round())
    assert j > 0 and j < CELLS
    old_limit = rate(co[j - 1].sum()) - rate(co[j, 0])
    out["crossed"] = dict(
        knot=j,
        u=START + j / DENSITY,
        offset=float((g[near] - j) / DENSITY),
        direction=float(direction[near] / DENSITY),
        old_left_minus_right=float(old_limit),
    )
    rows = []
    for reset in (True, False):
        for name, fn in (
            ("old", lambda x: table(x, co)),
            ("new", lambda x: joined(x, data)),
            ("analytic", exact),
        ):

            def value(z):
                trace = []
                h = sequence(motion(fn(0.75 * z)), reset=reset, trace=trace)
                return priced(h).square().sum() + sum(
                    b.square().sum() for group in trace for b in group
                )

            bp = float((torch.autograd.grad(value(z), z)[0] * v).sum())
            tests = []
            with torch.no_grad():
                for step in [2e-5, 2e-6]:
                    fd = float((value(z + step * v) - value(z - step * v)) / (2 * step))
                    tests.append(dict(step=step, fd=fd, err=abs(fd - bp)))
            rows.append(dict(reset=reset, mode=name, bp=bp, finite=tests))
        assert rows[-3]["finite"][0]["err"] > 1e-4
        assert max(r["finite"][0]["err"] for r in rows[-2:]) < 1e-5
    return dict(
        source=sources(
            "renewal_join.py",
            "renewal_join_test.py",
            "RENEWAL_FAST_PLAN.md",
            "renewal_check.json",
        ),
        torch=str(torch.__version__),
        grid=out,
        rows=rows,
    )


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), allow_nan=False, separators=(",", ":")))
