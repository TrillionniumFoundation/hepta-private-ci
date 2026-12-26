"""SHD classifier with a bijective temporal mixer driven by the terminal pair of prices."""

from pathlib import Path
import json, sys, math
import torch
from torch import nn
from torch.nn import functional as F
from hear_search import load
from quote_inverse import step, shift, phase, option, LO, HI
from quote_newton import recover, adjoint
from soft_record import encode
from relation_data import sha
from relation_results import read
from vocab_model import timer, digest

ARMS = [
    "physical",
    "no_phase",
    "no_option",
    "sigmoid",
    "linear_phase",
    "residual",
    "direct",
]
SEEDS = [431, 773, 991]
DEPTH = 4
WIDTH = 12
STEPS = 240


def links(j):
    ids = torch.arange(16 * WIDTH).reshape(16, WIDTH)
    first = torch.arange(16)[(torch.arange(16) & (1 << j)) == 0]
    result = torch.stack((ids[first], ids[first + (1 << j)]), -1).reshape(-1)
    assert torch.equal(result.sort().values, torch.arange(16 * WIDTH))
    return result, result.argsort()


LINKS = [links(j) for j in range(DEPTH)]


def pair(x, j):
    return x[:, LINKS[j][0]].reshape(len(x), -1, 2)


def unpair(x, j):
    return x.flatten(1)[:, LINKS[j][1]]


def center_constants():
    s = torch.tensor(1.0, dtype=torch.float64, requires_grad=True)
    m = option(s)
    derivative = torch.autograd.grad(m, s)[0]
    base = torch.full((2,), 0.5, dtype=torch.float64, requires_grad=True)
    f = phase(LO + (HI - LO) * base)
    gradient = torch.autograd.grad(f, base)[0]
    return (
        float(torch.logit(m.detach())),
        float(derivative / (m.detach() * (1 - m.detach()))),
        float(f.detach()),
        *map(float, gradient),
    )


class ReversibleMix(torch.autograd.Function):
    @staticmethod
    def forward(ctx, x, w):
        for j in range(DEPTH):
            x = unpair(step(pair(x, j), w[j], DEPTH), j)
        ctx.save_for_backward(x, w)
        return x

    @staticmethod
    @torch.autograd.function.once_differentiable
    def backward(ctx, g):
        x, w = ctx.saved_tensors
        delta = torch.empty_like(w)
        for j in reversed(range(DEPTH)):
            z, r, d = recover(pair(x, j), w[j], DEPTH)
            v, delta[j] = adjoint(z, w[j], DEPTH, pair(g, j), r, d)
            x = unpair(z, j)
            g = unpair(v, j)
        return g, delta


class Model(nn.Module):
    def __init__(self, arm):
        super().__init__()
        self.enc = nn.Linear(70, WIDTH)
        self.head = nn.Linear(16 * WIDTH, 20)
        if arm != "direct":
            self.w = nn.Parameter(0.5 * torch.randn(DEPTH, 8 * WIDTH, 3))
        self.arm = arm
        self.const = center_constants()

    def mix(self, x, kind):
        if kind == "direct":
            return x
        if kind == "physical":
            return ReversibleMix.apply(x, self.w)
        h, k, fc, fx, fy = self.const
        for j in range(DEPTH):
            z = pair(x, j)
            if kind in ("wire", "auto", "no_phase", "no_option"):
                mode = "option" if kind in ("wire", "auto") else kind
                out = step(z, self.w[j], DEPTH, physical=kind == "wire", mode=mode)
            else:
                u, v = z.unbind(-1)
                if kind == "residual":
                    a, b, c = self.w[j].unbind(-1)
                    F0 = (
                        a + 0.5 * b.tanh() * (u - v) + 2 * c.tanh() * (u + v - 1)
                    ).tanh() / 16
                elif kind == "linear_phase":
                    f = fc + fx * (u - 0.5) + fy * (v - 0.5)
                    F0 = shift(u, v, f, option(u + v), self.w[j])
                elif kind == "sigmoid":
                    r = (h + k * (u + v - 1)).sigmoid()
                    F0 = shift(u, v, phase(LO + (HI - LO) * z), r, self.w[j])
                else:
                    raise ValueError(kind)
                out = torch.stack([u + F0 / DEPTH, v - F0 / DEPTH], -1)
            x = unpair(out, j)
        return x

    def forward(self, x, mode=None):
        a = self.enc(x).sigmoid().flatten(1)
        z = self.mix(a, mode or self.arm)
        return self.head(4 * (z - 0.5))


def parity(m, x):
    a = m.enc(x).sigmoid().flatten(1).detach()
    y = m.mix(a, "physical").detach()
    q = y.clone()
    with torch.no_grad():
        for j in reversed(range(DEPTH)):
            q = unpair(recover(pair(q, j), m.w[j], DEPTH)[0], j)
    residual = float((q - a).abs().max())
    arms = {}
    for mode in ("physical", "auto", "wire"):
        b = x.clone().requires_grad_(True)
        y = m(b, mode)
        loss = y.sin().sum() + 0.03 * y.square().sum()
        g = torch.autograd.grad(loss, (b, *m.parameters()))
        arms[mode] = [y.detach(), *g]
    err = {
        k: [float((t - u).abs().max()) for t, u in zip(v, arms["auto"], strict=True)]
        for k, v in arms.items()
    }
    assert max(max(v) for v in err.values()) < 1.0e-7 and residual < 1e-9
    return dict(recovered=residual, errors=err)


def inputs(path):
    (x, y, p), (u, v, q) = load(path, True)
    train = p != 11
    z = x.double().sqrt()
    mu = z[train].mean((0, 1))
    sd = z[train].std((0, 1), correction=0).clamp_min(1e-5)
    z = (z - mu) / sd
    a = (u.double().sqrt() - mu) / sd
    assert len(x[train]) == 7158 and len(x[~train]) == 998 and len(a) == 2264
    return (z[train], y[train]), (z[~train], y[~train]), (a, v, q)


@torch.no_grad()
def test(m, x, y):
    logits = torch.cat([m(a) for a in x.split(128)])
    assert torch.isfinite(logits).all()
    pred = logits.argmax(1)
    return dict(
        n=len(x), hits=int((pred == y).sum()), loss=float(F.cross_entropy(logits, y))
    ), pred


def trial(arm, seed, train, dev, evaluation):
    torch.manual_seed(seed)
    model = Model(arm)
    head = digest(
        torch.cat(
            [
                p.detach().flatten()
                for layer in (model.enc, model.head)
                for p in layer.parameters()
            ]
        )
    )
    init = None if arm == "direct" else digest(model.w)
    X, Y = train
    ix = torch.randint(
        len(Y), (STEPS, 128), generator=torch.Generator().manual_seed(8511 + seed)
    )
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.01, weight_decay=0.01)
    path = []
    best = -1
    for start in range(0, STEPS, 20):
        clock = {}
        costs = []
        with timer(clock, "fit"):
            for batch in ix[start : start + 20]:
                optimizer.zero_grad(set_to_none=True)
                scores = model(X[batch])
                loss = F.cross_entropy(scores, Y[batch])
                loss.backward()
                optimizer.step()
                costs.append(float(loss.detach()))
        with timer(clock, "valid"):
            val, _ = test(model, *dev)
        path.append(dict(steps=start + 20, fit=costs, valid=val, time=clock))
        assert all(map(math.isfinite, costs))
        if val["hits"] > best:
            best = val["hits"]
            step0 = start + 20
            state = {k: v.detach().clone() for k, v in model.state_dict().items()}
    model.load_state_dict(state)
    verify = parity(model, dev[0][:2]) if arm == "physical" else {}
    x, y, p = evaluation
    with timer(t := {}, "test"):
        result, pred = test(model, x, y)
    take = (p == 4) | (p == 5)
    assert int(take.sum()) == 1840
    result.update(
        held=int((pred[take] == y[take]).sum()),
        prediction=encode(pred.numpy().astype("u1")),
    )
    n = sum(q.numel() for q in model.parameters())
    return dict(
        arm=arm,
        seed=seed,
        init=head,
        mixer=init,
        order=digest(ix),
        parameters=n,
        effective=n - (DEPTH * WIDTH * 8 if arm in ("no_phase", "no_option") else 0),
        trace=path,
        selected=step0,
        constants=model.const,
        verification=verify,
        test=result,
        clock=t,
    )


def save(p, d):
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, separators=(",", ":"), allow_nan=False) + "\n")
    tmp.replace(p)


def run(path, out, only=None):
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    out.mkdir(exist_ok=True)
    train, dev, ev = inputs(path)
    files = [
        "SHD_REV_PLAN.md",
        "shd_reversible.py",
        "quote_newton.py",
        "quote_inverse.py",
        "abandonment.py",
        "pair_clock.py",
        "hear_search.py",
        "../clock.json",
        "../quotes.py",
    ]
    fixed = dict(
        sources={k: sha(k) for k in files},
        model=ARMS,
        seeds=SEEDS,
        torch=str(torch.__version__),
        labels=encode(ev[1].numpy().astype("u1")),
        people=encode(ev[2].numpy().astype("u1")),
    )
    p = out / "shd_rev_index.json"
    if p.exists():
        assert read(p) == fixed
    else:
        save(p, fixed)
    for j, seed in enumerate(SEEDS):
        if only is not None and seed != int(only):
            continue
        order = ARMS[2 * j :] + ARMS[: 2 * j]
        rows = []
        for arm in order:
            dest = out / f"shd_rev_{seed}_{arm}.json"
            if not dest.exists():
                d = trial(arm, seed, train, dev, ev)
                save(dest, d)
            r = read(dest)
            print(
                arm,
                seed,
                r["selected"],
                r["test"]["hits"],
                r["test"]["held"],
                flush=True,
            )
            rows.append(r)
        assert (
            len(set(d["init"] for d in rows)) == len(set(d["order"] for d in rows)) == 1
        )
        assert len({d["mixer"] for d in rows if d["mixer"] is not None}) == 1


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), *sys.argv[3:])
