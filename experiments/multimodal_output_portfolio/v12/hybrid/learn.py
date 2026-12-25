"""Reparameterize the spectral factors, then genuinely update all four heads and the cell."""
import sys
import json
import math
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent/"joint"), str(HERE.parent/"structure")]
import numpy as np
import torch
from torch.nn import functional as F
from scipy.special import logsumexp
import train as base
from model import train as structural

GRID = 2048


def factors(batch):
    x, y, ids = batch
    return structural([v.numpy().astype(float) for v in x],
                      [v.numpy().astype(float) for v in y], ids.numpy())


@torch.no_grad()
def initialize(net, fitted):
    heads, means, noise = fitted
    for m, (u, v) in enumerate(heads):
        # [c,frequency group,a,within group] -> [a,1,c,dimension]
        a = u.transpose(2, 0, 1, 3).reshape(4, 1, 4, -1)
        b = v.transpose(2, 0, 1)[None]
        if m < 2:
            a = a / math.sqrt(8 if m == 0 else 32)
        # Match average factor norms without changing the product.
        gain = math.sqrt(np.linalg.norm(b)/np.linalg.norm(a))
        a, b = a*gain, b/gain
        def pack(z):
            if np.iscomplexobj(z):
                z = np.stack([z.real, z.imag], -1).reshape(*z.shape[:-1], -1)
            return torch.tensor(z, dtype=torch.float32)
        net.heads.u[m].copy_(pack(a))
        net.heads.v[m].copy_(pack(b))
    tables = net.heads()
    for m, t in enumerate(tables):
        v = t.numpy()
        if m == 0:
            p = v.reshape(-1, 4, 8).clip(min=0)+1e-6
            v = (p/p.sum(-1, keepdims=True)).reshape(64, -1)
        np.testing.assert_allclose(v, means[m], atol=2e-6)
    # Uniform grid in root mean squared residual. Beyond the last bin
    # continue the last secant in squared residual, as a declared approximation.
    scales = []
    for m, (slope, offset) in enumerate(noise):
        x = np.linspace(0., 2., GRID+1)**2 * means[m].shape[1]
        scales.append(logsumexp(x[:, None]*slope + offset, axis=1))
    net.register_buffer("lookup", torch.tensor(np.stack(scales), dtype=torch.float32))


def lookup(net, m, d):
    index = (d.detach().sqrt()*(GRID/2)).long().clamp(0, GRID-1)
    a = net.lookup[m]
    w = (d*(GRID/2)**2-index.float().square())/(2*index+1)
    return a[index] + w*(a[index+1]-a[index])


class Mixed(base.Joint):
    def forward(self, xs, tables, fixed=False):
        evidence, features = [], []
        for m, (x, z) in enumerate(zip(xs, tables, strict=True)):
            present = x.abs().sum(1)>0
            d = base.match(x, z)
            best = d.topk(2, largest=False, sorted=True).values
            features.extend([present.float(), best[:, 0].sqrt(), best[:, 1].sqrt(),
                             x.square().mean(-1).sqrt()])
            ll = lookup(self, m, d)
            evidence.append((ll-ll.max(1, keepdim=True).values)*present[:, None])
        e = torch.stack(evidence, dim=1)
        if fixed:
            return e.sum(1)
        h = self.embed(torch.stack(features, 1)).tanh()
        zero = torch.zeros_like(h)
        h, state = self.core(h, (h, zero, zero, zero))
        h, _ = self.core(h, state)
        weight = .1+1.8*self.scale(h).sigmoid()
        return (weight[:, :, None]*e).sum(1)


def fit(seed, mode, kind, batch, fitted, epochs=10):
    torch.manual_seed(seed)
    net = (Mixed if kind == "mixture" else base.Joint)(mode)
    initialize(net, fitted)
    rows = base.teacher(batch)
    warm = {k: v.clone() for k, v in net.state_dict().items()}
    x, y, labels = batch
    opt = torch.optim.Adam([{"params": net.heads.parameters(), "lr": .0002},
                            {"params": list(net.core.parameters())+list(net.embed.parameters())
                             +list(net.scale.parameters()), "lr": .003}])
    values = []
    for _ in range(epochs):
        for ix in torch.randperm(len(labels)).split(256):
            tables = net.heads()
            logits = net([v[ix] for v in x], tables)
            utility = base.payoff([v[ix] for v in y], tables)
            risk = ((-base.ETA*utility).exp()*logits.softmax(-1)).sum(1).mean().log()/base.ETA
            loss = risk + .05*F.cross_entropy(logits, labels[ix]) + 10*base.reconstruction(tables, rows)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1., error_if_nonfinite=True)
            opt.step()
        values.append(float(loss.detach()))
    moves = {k: float(sum((v-warm[n]).square().sum() for n, v in net.state_dict().items()
                          if n.startswith(k)).sqrt()) for k in ("heads", "core", "embed", "scale")}
    return net, warm, moves, values


def run():
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    batch = base.make("train")
    fitted = factors(batch)
    base.SPLITS.update(confirm=(4096, 172834810, False), confirm_ood=(4096, 172834811, True))
    tests = {n:base.make(n) for n in ("test", "ood", "confirm", "confirm_ood")}
    labels = base.dictionary("cpu")
    results = dict(torch=torch.__version__, numpy=np.__version__,
                   train_hash=base.checksum(batch[0]+batch[1]+[batch[2]]),
                   inputs={k:base.checksum(v[0]+v[1]+[v[2]]) for k,v in tests.items()}, rows=[])
    def record(net, fixed, **fields):
        row = dict(**fields, fixed=fixed, state=base.checksum(net.state_dict().values()))
        for k, ds in tests.items():
            row[k] = base.evaluate(net, ds, labels, fixed)
        print(fields["kind"], fields["mode"], fields["seed"],
              [row[k]["joint"] for k in tests], flush=True, file=sys.stderr)
        results["rows"].append(row)
    for kind in ("profile", "mixture"):
        for seed in (11, 23, 37):
            for mode in ("ordinary", "hepta"):
                start = time.perf_counter()
                net, warm, moves, values = fit(seed, mode, kind, batch, fitted)
                assert all(value>0 for value in moves.values())
                assert sum(p.numel() for p in net.parameters()) == 8028
                record(net, False, seed=seed, kind=kind, mode=mode,
                       seconds=time.perf_counter()-start, changes=moves, history=values)
                if seed == 11 and mode == "ordinary":
                    net.load_state_dict(warm)
                    record(net, True, kind=kind, seed=seed, mode="unscaled")
    return results


if __name__ == "__main__":
    print(json.dumps(run(), allow_nan=False, separators=(",", ":")))
