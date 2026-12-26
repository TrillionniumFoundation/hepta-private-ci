"""Independent checks of the SHD specialization against a 33-state two-recovery resolvent."""

import sys, json, torch
from hit_label import lookup, exact, table, START, DENSITY
from renewal_speech import sequence, priced, motion, feature, axes, RHO, sources
from shd_reversible import inputs
from renewal_hit import dense, forward
from hit_scale import read, quote, inverse, unit


def reference(t, reset, use_dense):
    x = t.new_zeros((len(t), 12, 33))
    x[..., 15] = 1.0
    gamma = t.new_tensor([1.6, 1.6])
    R = x[0, :2, :31].clone()
    initial = x
    out = []
    for step in t.unbind(1):
        if reset:
            x = initial
        w = x[..., :31].sum(-1, True) + RHO * x[..., 31:].sum(-1, True)
        f = dense if use_dense else forward
        x, q = f(x, step, t.new_tensor(1.0), gamma, R)[:2]
        out.append(
            [q / (w + RHO * q.sum(-1, True)), q, x[..., :31], x[..., 31:].sum(-1, True)]
        )
    return [torch.stack(z, 1) for z in zip(*out, strict=True)]


def compare(z, co, reset):
    u = z.detach().clone().requires_grad_(True)
    m = motion(table(0.75 * u, co))
    trace = []
    h = sequence(m, reset=reset, trace=trace)
    got = [h]
    if not reset:
        p, r, q = [torch.stack(k, 1) for k in zip(*trace, strict=True)]
        got.extend([q, p, r])

    def scalar(o):
        return priced(o[0]).square().sum() + sum(a.square().sum() for a in o[1:])

    y = scalar(got)
    g = torch.autograd.grad(y, u, retain_graph=True)[0]
    out = {}
    for kind in (True, False):
        base = reference(m, reset, kind)[: len(got)]
        err = [
            float((a - b).detach().abs().max()) for a, b in zip(got, base, strict=True)
        ]
        adj = torch.autograd.grad(scalar(base), u, retain_graph=True)[0]
        gap = float((adj - g).abs().max())
        assert max(err + [gap]) < 1e-8
        out["dense" if kind else "scan"] = dict(error=err, bp=gap)
    with torch.no_grad():
        direction = torch.randn(
            z.shape, dtype=z.dtype, generator=torch.Generator().manual_seed(911)
        )

        def value(x):
            t = motion(table(0.75 * x, co))
            track = []
            H = sequence(t, reset=reset, trace=track)
            return scalar([H] + [torch.stack(j, 1) for j in zip(*track, strict=True)])

        bp = (g * direction).sum()
        grid = (0.75 * z - START) * DENSITY
        dist = (grid - grid.round()).abs() / (
            0.75 * DENSITY * direction.abs()
        ).clamp_min(1e-15)
        strict = min(2e-6, float(dist.min()) * 0.8)
        assert strict > 1e-9
        out["finite"] = []
        for step in [2e-5, strict]:
            fd = (value(z + step * direction) - value(z - step * direction)) / (
                2 * step
            )
            out["finite"].append(
                dict(
                    step=step,
                    fd=float(fd),
                    bp=float(bp),
                    error=float(abs(fd - bp)),
                    crossed=int((dist <= step).sum()),
                )
            )
        assert int((dist <= strict).sum()) == 0
        assert abs(fd - bp) < 1e-5 * (1 + abs(bp))
        obs = inverse(read(quote(unit(h.log(), "odds"))), "odds")
        out["roundtrip"] = float((h - obs).abs().max())
        assert out["roundtrip"] < 1e-9
    return out


@torch.no_grad()
def full(z, co):
    worst = {}
    for a in z.split(96):
        track = []
        t = motion(table(0.75 * a, co))
        h = sequence(t, trace=track)
        p, r, q = [torch.stack(k, 1) for k in zip(*track, strict=True)]
        assert (
            min(float(k.min()) for k in (p, r, q, h)) >= 0
            and float(h.sum(-1).max()) < 1.0
        )
        msg = priced(h)
        high = feature(a, "renew")
        row = dict(
            mass=float((p.sum(-1, True) + r - 1).abs().max()),
            counts=float(q.sum(-1).max()),
            rate=float((exact(0.75 * a) - table(0.75 * a, co)).abs().max()),
            price=float((msg - high).abs().max()),
            upper=float(h.sum(-1).max()),
            logfloor=float(-h.log().min()),
            max_abs_input=float(0.75 * a.abs().max()),
        )
        for k, v in row.items():
            worst[k] = max(worst.get(k, 0), v)
    assert worst["mass"] < 1e-9 and worst["price"] < 1e-4
    return worst


def run(path):
    torch.set_num_threads(1)
    data = inputs(path)
    co = lookup().double()
    tests = {}
    for key in ["pca", "weighted"]:
        p = axes(*data[0], key)
        z = torch.cat([a[0] @ p for a in data])
        sel = z[::1111][:6]
        tests[key] = dict(
            reset=compare(sel, co, True),
            renew=compare(sel, co, False),
            full=full(z, co),
            shape=list(z.shape),
        )
        print(key, file=sys.stderr, flush=True)
    return dict(
        source=sources("renewal_check.py"), version=str(torch.__version__), tests=tests
    )


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), allow_nan=False, separators=(",", ":")))
