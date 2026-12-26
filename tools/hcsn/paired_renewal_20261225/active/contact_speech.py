"""Compare the cold unit across the true threshold range with warm firing and binary LIF."""

import sys
from pathlib import Path
import torch
from torch import nn
from torch.nn import functional as F
from quotes import GAMMA, Q0
from abandonment import rate
from cold_contact import net_drive, encode as prices, read as unpack, onset, mean
from stochastic_clock import MU, PERIOD, WARM
from shd_reversible import inputs, SEEDS, STEPS, WIDTH, test, save
from vocab_model import timer, digest
from soft_record import encode
from relation_data import sha
from relation_results import read, check

ARMS = ["cold", "warm", "original", "empty", "lowpass", "sigmoid", "lif"]


def drive(u):
    return -GAMMA * (0.20 - 0.40 * u.tanh())


def net(u):
    return net_drive(drive(u), u.new_tensor(Q0))


def smooth(h):
    a = torch.zeros_like(h[..., 0])
    result = []
    for v in h.unbind(-1):
        a = 0.5 * (v + a)
        result.append(a)
    return torch.stack(result, -1)


def lif(u):
    v = torch.zeros_like(u[..., 0])
    result = []
    for x in u.tanh().unbind(-1):
        v = 0.5 * v + x
        j = v - 0.5
        proxy = j / (1.0 + j.abs())
        spike = (j > 0).to(x) + (proxy - proxy.detach())
        v = v - 0.5 * spike
        result.append(spike)
    return torch.stack(result, -1)


def excess(h, initial):
    row = F.pad(h, (2, 0))
    a, b = row[..., 1:-1], row[..., :-2]
    s = torch.stack([torch.zeros_like(a), a, a + b], -1) + initial
    return 10.0 * ((mean(s + h[..., None]) - mean(s)).mean(-1) / MU - h)


class Speech(nn.Module):
    def __init__(self, arm):
        super().__init__()
        self.enc = nn.Linear(70, WIDTH)
        self.head = nn.Linear(16 * WIDTH * 2, 20)
        self.arm = arm
        assert arm in ARMS
        self.warm = WARM if arm in ("warm", "original") else 0.0
        z = torch.tensor(0.0, requires_grad=True)
        h = onset(net(z))
        d = torch.autograd.grad(h, z)[0]
        h = h.detach()
        self.a = float(h.logit())
        self.b = float(d / (h * (1.0 - h)))
        self.r0 = float(h) if arm != "lif" else 0.0
        self.r1 = float(excess(h.expand(3), self.warm)[-1])
        if arm == "lowpass":
            self.r1 = self.r0
        if arm in ("empty", "lif"):
            self.r1 = 0.0

    def features(self, u, wire=False):
        if wire:
            assert self.arm == "cold"
            b, _ = prices(drive(u), u.new_tensor(Q0))
            d, c = unpack(b).unbind(-1)
            return d * (PERIOD / MU), 10.0 * ((c - d) * (PERIOD / MU))
        if self.arm == "lif":
            h = lif(u)
            return h, smooth(h)
        if self.arm == "sigmoid":
            h = (self.a + self.b * u).sigmoid()
        else:
            H = net(u)
            h = rate(H) if self.arm == "original" else onset(H)
        if self.arm == "lowpass":
            return h, smooth(h)
        if self.arm == "empty":
            return h, h * 0.0
        return h, excess(h, self.warm)

    def forward(self, x, wire=False):
        h, r = self.features(self.enc(x).transpose(1, 2), wire)
        return self.head(6.0 * torch.stack((h - self.r0, r - self.r1), -1).flatten(1))


def parity(m, x):
    targets = []
    for wire in (False, True):
        v = x.clone().requires_grad_(True)
        y = m(v, wire)
        g = torch.autograd.grad(y.sin().sum(), (v, *m.parameters()))
        targets.append((y.detach(), *g))
    err = [float((a - b).abs().max()) for a, b in zip(*targets, strict=True)]
    assert max(err) < 1.0e-6 and torch.equal(*(u[0].argmax(1) for u in targets))
    return err


@torch.no_grad()
def measure(m, x):
    bins = []
    for b in x.split(128):
        u = m.enc(b).transpose(1, 2)
        h, _ = m.features(u)
        depth = -drive(u) / GAMMA
        H = net(u)
        bins.append(
            [
                h.numel(),
                int((h == 0).sum()),
                int((h > 0).sum()),
                int((depth <= 0).sum()),
                int(((depth[..., 1:] <= 0) != (depth[..., :-1] <= 0)).sum()),
                int((H <= 0).sum()),
                int(((H > 0) & (H < 0.25)).sum()),
                int(((h[..., 1:] > 0) != (h[..., :-1] > 0)).sum()),
            ]
        )
    counts = torch.tensor(bins).sum(0).tolist()
    if m.arm not in ("lif", "sigmoid"):
        assert counts[1] == counts[5]
    return dict(
        zip(
            "n silent active distance_nonpositive distance_cross would_rest local active_cross".split(),
            counts,
        )
    )


def train(arm, seed, batches, order):
    (x, y), dev, ev = batches
    torch.manual_seed(seed)
    m = Speech(arm)
    n = sum(p.numel() for p in m.parameters())
    init = digest(torch.cat([p.detach().flatten() for p in m.parameters()]))
    idx = torch.randint(
        len(y), (STEPS, 128), generator=torch.Generator().manual_seed(seed + 8511)
    )
    assert digest(idx) == order
    opt = torch.optim.AdamW(m.parameters(), lr=0.01, weight_decay=0.01)
    best = -1
    trace = []
    for i in range(0, STEPS, 20):
        t = {}
        losses = []
        with timer(t, "fit"):
            for sample in idx[i : i + 20]:
                opt.zero_grad(set_to_none=True)
                loss = F.cross_entropy(m(x[sample]), y[sample])
                loss.backward()
                opt.step()
                losses.append(float(loss.detach()))
        with timer(t, "valid"):
            score, _ = test(m, *dev)
        trace.append(dict(steps=i + 20, valid=score, loss=losses, clock=t))
        if score["hits"] > best:
            best = score["hits"]
            selected = i + 20
            state = {k: v.detach().clone() for k, v in m.state_dict().items()}
    m.load_state_dict(state)
    wire = parity(m, dev[0][:8]) if arm == "cold" else []
    x, y, s = ev
    with timer(t := {}, "test"):
        score, pred = test(m, x, y)
    score["prediction"] = encode(pred.numpy().astype("u1"))
    score["held"] = int(((pred == y) & ((s == 4) | (s == 5))).sum())
    return dict(
        arm=arm,
        seed=seed,
        init=init,
        order=order,
        parameters=n,
        active=n - (16 * WIDTH * 20 if arm == "empty" else 0),
        center=[m.r0, m.r1, m.a, m.b],
        trace=trace,
        selected=selected,
        wire=wire,
        test=score,
        clock=t,
        coverage=measure(m, x),
        weights={k: digest(v) for k, v in state.items()},
    )


def run(path, out, seed):
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    batches = inputs(path)
    out.mkdir(exist_ok=True)
    slot = SEEDS.index(seed)
    names = ARMS[2 * slot :] + ARMS[: 2 * slot]
    parent = f"counts_{seed}.json"
    old = read(parent)
    check(old["fixed"]["sources"])
    ref = old["rows"][0]
    files = [
        "CONTACT_SHD_PLAN.md",
        "contact_speech.py",
        "cold_contact.py",
        "shd_reversible.py",
        "shd_rev_index.json",
        "stochastic_clock.py",
        "abandonment.py",
        "../quotes.py",
        "quote_inverse.py",
        parent,
    ]
    fixed = dict(
        sources={p: sha(p) for p in files},
        seed=seed,
        order=names,
        torch=str(torch.__version__),
    )
    for m in names:
        dest = out / f"crossing_{seed}_{m}.json"
        if dest.exists():
            assert read(dest)["fixed"] == fixed
            continue
        row = train(m, seed, batches, ref["order"])
        assert row["init"] == ref["init"]
        save(dest, dict(fixed=fixed, row=row))
        print(seed, m, row["selected"], row["test"]["held"], row["wire"], flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
