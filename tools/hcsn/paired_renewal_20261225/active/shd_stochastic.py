"""A controlled event-mass SHD experiment on expected finite-window spike counts."""

from pathlib import Path
import sys
import torch
from torch import nn
from torch.nn import functional as F
from shd_reversible import inputs, SEEDS, STEPS, WIDTH, test, save
from stochastic_clock import counts, mean_max, MU, WARM, PERIOD, neuron, decode
from quote_newton import contract_pair
from quotes import Q0, GAMMA
from vocab_model import timer, digest
from soft_record import encode
from relation_results import read
from relation_data import sha

ARMS = ["ages", "empty", "cold", "lowpass", "mean", "long", "sigmoid"]


class ClockRate(torch.autograd.Function):
    @staticmethod
    def forward(ctx, t):
        r, d = contract_pair(t)
        ctx.save_for_backward(d)
        return r

    @staticmethod
    @torch.autograd.function.once_differentiable
    def backward(ctx, g):
        return ctx.saved_tensors[0] * g


def extra(h, arm):
    if arm in ("ages", "sigmoid"):
        return 10 * (counts(h)[0][..., 1] * (PERIOD / MU) - h)
    if arm == "cold":
        init = mean_max(h.new_tensor(WARM))
        return 10 * ((mean_max(h + WARM) - init) / MU - h)
    if arm == "empty":
        return h * 0
    if arm == "lowpass":
        rows = []
        a = torch.zeros_like(h[..., 0])
        for t in h.unbind(-1):
            a = 0.5 * (a + t)
            rows.append(a)
        return torch.stack(rows, -1)
    if arm == "mean":
        x = F.pad(h, (2, 0))
        return (x[..., :-2] + x[..., 1:-1] + x[..., 2:]) / 3
    if arm == "long":
        cumulative = h.cumsum(-1) + WARM
        m = mean_max(F.pad(cumulative, (1, 0), value=WARM))
        return 10 * (m.diff(dim=-1) / MU - h)
    raise ValueError(arm)


class Classifier(nn.Module):
    def __init__(self, arm):
        super().__init__()
        self.arm = arm
        self.enc = nn.Linear(70, WIDTH)
        self.read = nn.Linear(16 * WIDTH * 2, 20)
        s, d = contract_pair(torch.tensor(1.0))
        self.r0 = float(s)
        self.b = float(torch.logit(s))
        self.c = float(-d / (s * (1 - s)))
        self.r1 = float(extra(s.expand(3), "ages")[-1])
        if arm == "empty":
            self.r1 = 0.0
        if arm == "cold":
            self.r1 = float(extra(s.expand(3), "cold")[-1])
        if arm in ("mean", "lowpass"):
            self.r1 = self.r0

    def forward(self, x, wire=False):
        u = self.enc(x).transpose(1, 2)
        a = u.tanh()
        if wire:
            assert self.arm == "ages"
            z = 0.18 - 0.08 * a
            y, _ = neuron(-GAMMA * z, torch.full_like(a, Q0))
            h, j = decode(y, grad=True)
            d = 10 * (j * (PERIOD / MU) - h)
        else:
            h = (
                (self.b + self.c * a).sigmoid()
                if self.arm == "sigmoid"
                else ClockRate.apply(1 - a)
            )
            d = extra(h, self.arm)
        return self.read(6 * (torch.stack((h - self.r0, d - self.r1), -1).flatten(1)))


def parity(net, x):
    values = []
    for wire in [False, True]:
        a = x.clone().requires_grad_(True)
        y = net(a, wire=wire)
        g = torch.autograd.grad(y.sin().sum(), (a, *net.parameters()))
        values.append([y.detach(), *g])
    err = [float((u - v).abs().max()) for u, v in zip(*values, strict=True)]
    assert max(err) < 1e-6 and torch.equal(
        values[0][0].argmax(1), values[1][0].argmax(1)
    )
    return err


def run_one(arm, seed, train, dev, ev):
    torch.manual_seed(seed)
    m = Classifier(arm)
    init = digest(torch.cat([p.detach().flatten() for p in m.parameters()]))
    n = sum(p.numel() for p in m.parameters())
    x, y = train
    ix = torch.randint(
        len(y), (STEPS, 128), generator=torch.Generator().manual_seed(seed + 8511)
    )
    assert digest(ix) == read(f"shd_rev_{seed}_physical.json")["order"]
    optimizer = torch.optim.AdamW(m.parameters(), lr=0.01, weight_decay=0.01)
    best = -1
    trace = []
    for k in range(0, STEPS, 20):
        clock = {}
        losses = []
        with timer(clock, "fit"):
            for j in ix[k : k + 20]:
                optimizer.zero_grad(set_to_none=True)
                loss = F.cross_entropy(m(x[j]), y[j])
                loss.backward()
                optimizer.step()
                losses.append(float(loss.detach()))
        with timer(clock, "validation"):
            score, _ = test(m, *dev)
        trace.append(dict(steps=k + 20, fit=losses, valid=score, time=clock))
        if score["hits"] > best:
            best = score["hits"]
            at = k + 20
            saved = {k: v.detach().clone() for k, v in m.state_dict().items()}
    m.load_state_dict(saved)
    err = parity(m, dev[0][:4]) if arm == "ages" else []
    x, y, s = ev
    with timer(t := {}, "test"):
        summary, pred = test(m, x, y)
    summary["prediction"] = encode(pred.numpy().astype("u1"))
    take = (s == 4) | (s == 5)
    summary["held"] = int((pred[take] == y[take]).sum())
    return dict(
        seed=seed,
        arm=arm,
        init=init,
        order=digest(ix),
        parameters=n,
        active=n - (16 * WIDTH * 20 if arm == "empty" else 0),
        center=[m.r0, m.r1, m.b, m.c],
        trace=trace,
        selected=at,
        wire=err,
        test=summary,
        clock=t,
    )


def run(path, out, seed):
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    out.mkdir(exist_ok=True)
    seed = int(seed)
    split = inputs(path)
    files = [
        "STOCHASTIC_SHD_PLAN.md",
        "shd_stochastic.py",
        "shd_reversible.py",
        "quote_newton.py",
        "stochastic_clock.py",
        "abandonment.py",
        "shd_rev_index.json",
        "../quotes.py",
        "quote_inverse.py",
        f"shd_rev_{seed}_physical.json",
    ]
    fixed = dict(
        sources={k: sha(k) for k in files},
        seed=seed,
        arms=ARMS,
        torch=str(torch.__version__),
    )
    outfile = out / f"counts_{seed}.json"
    d = read(outfile) if outfile.exists() else dict(fixed=fixed, rows=[])
    assert d["fixed"] == fixed
    j = SEEDS.index(seed) * 2
    for i, arm in enumerate(ARMS[j:] + ARMS[:j]):
        if i < len(d["rows"]):
            assert d["rows"][i]["arm"] == arm
            continue
        row = run_one(arm, seed, *split)
        d["rows"].append(row)
        print(
            seed,
            arm,
            row["selected"],
            row["test"]["hits"],
            row["test"]["held"],
            row["wire"],
            flush=True,
        )
        save(outfile, d)
    assert len({a["init"] for a in d["rows"]}) == 1


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
