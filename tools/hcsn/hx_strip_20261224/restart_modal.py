"""One shared encoder, four target heads, six trained and six untrained input conditions."""

import argparse
from pathlib import Path
import json
import random
from hashlib import sha256
from time import process_time as cpu
import numpy as np
import torch
from torch import nn
from quality import SEEDS
from av_boundary import AVBoundaryMemory
import restart_native as boundary
import roll_native as control

KEYS = "AIVT"
SL = {k: slice(i, j) for k, i, j in zip(KEYS, [0, 36, 77, 109], [36, 77, 109, 136])}
TRAIN = ("A_V", "V_A", "AIT_V", "VIT_A", "AVT_I", "AVI_T")
TEST = ("AI_V", "VI_A", "AT_V", "VT_A", "AV_I", "AV_T")
CODES = ("q", "z", "qt", "zt", "tanh", "ssm", "linear", "lif")
RUNS = ["raw"] + [m + "_" + k for k in CODES for m in ("bp", "write")] + ["bp_attention"]
FRAMES = 8


def digest(y):
    return sha256(y.detach().contiguous().numpy().tobytes()).hexdigest()


def external(folder):
    meta = json.loads(Path(__file__).with_name("roll_rav.json").read_text())["source"]
    raw = []
    for ref in meta:
        with np.load(folder / "public_rav" / f"rav_{ref['actor']:02}.npz", allow_pickle=False) as a:
            s, m = a["audio"], a["motion"]
            assert sha256(s.tobytes() + m.tobytes()).hexdigest() == ref["digest"]
            raw.append((s, m))
    a, v = AVBoundaryMemory().prepare(
        *(torch.from_numpy(np.concatenate(t, 0)).unflatten(0, (-1, 6)) for t in zip(*raw))
    )
    return {"A": a.flatten(0, 1).float(), "V": v.flatten(0, 1).float()}


def pair(x, task):
    source, key = task.split("_")
    assert key not in source
    n = len(x[key])
    mask = torch.tensor([k in source for k in KEYS], dtype=torch.float)
    views = [x[k] if k in source else torch.zeros(n, 8, SL[k].stop - SL[k].start) for k in KEYS]
    u = torch.cat(views + [mask.expand(n, 8, 4), torch.eye(8).expand(n, 8, 8)], -1)
    assert u[:, :, SL[key]].abs().max() == 0
    return u, x[key]


def load(folder):
    from cross_view import examples

    a, g, s, _ = examples()
    assert g.bincount().tolist() == [168, 24, 114, 37]
    group = g.repeat_interleave(6)
    person = s.repeat_interleave(6)
    mu = {k: v[group == 0].double().mean(0).float() for k, v in a.items()}

    def zero(v):
        return {k: x - mu[k] for k, x in v.items()}

    data = []
    for i in range(4):
        data.append((zero({k: x[group == i] for k, x in a.items()}), person[group == i]))
    data.append((zero(external(folder)), torch.arange(24).repeat_interleave(48)))
    hashes = [{k: digest(x) for k, x in v.items()} for v, t in data]
    return data, hashes, mu


def batch(a):
    x = []
    target = []
    m = []
    for key in TRAIN:
        d, y = pair(a, key)
        z = d.new_zeros((len(y), 8, 136))
        sl = SL[key[-1]]
        z[:, :, sl] = y
        # The weights sum to one within each time slice and each held-out view.
        mask = d.new_zeros((len(y), 1, 136))
        mask[:, :, sl] = 1.0 / y.shape[2]
        x.append(d)
        target.append(z)
        m.append(mask)
    return tuple(torch.cat(t) for t in (x, target, m))


class Model(nn.Module):
    def __init__(self, code, seed):
        super().__init__()
        self.code = code
        torch.manual_seed(seed)
        if code == "raw":
            self.layers = nn.ModuleList()
            self.head = nn.Linear(148, 136)
        elif code == "attention":
            self.front = nn.Linear(148, 16)
            self.att = nn.TransformerEncoderLayer(
                16, 4, 52, activation="gelu", batch_first=True, dropout=0.0, norm_first=True
            )
            self.head = nn.Linear(16, 136)
            self.register_buffer("mask", torch.ones(8, 8, dtype=torch.bool).triu(1))
        else:
            self.layers = nn.ModuleList([nn.Linear(148, 24), nn.Linear(24, 24)])
            self.head = nn.Linear(24, 136)

    def stage(self, layer, x):
        y = layer(x)
        if self.code in ("q", "z", "qt", "zt"):
            return boundary.logflow(y, self.code[0], simple=len(self.code) == 2)
        if self.code == "linear":
            return y
        return control.native(y, mode=self.code)[0]

    def encode(self, x):
        if self.code == "attention":
            return self.att(self.front(x), src_mask=self.mask, is_causal=True)
        for l in self.layers:
            x = self.stage(l, x)
        return x

    def forward(self, x):
        return self.head(self.encode(x))


def ridge(x, y, k=0.005):
    mu = x.mean(0)
    u = y.mean(0)
    t = x - mu
    g = t.T @ t
    g.diagonal().add_(k * len(t))
    w = torch.cholesky_solve(t.T @ (y - u), torch.linalg.cholesky(g))
    return w, u - mu @ w


@torch.no_grad()
def write(net, data, seed):
    g = torch.Generator().manual_seed(seed + 71)
    x, y, m = data
    labels = (y * m.sqrt()).flatten(0, 1).double()
    history = []
    for l in net.layers:
        a = x.flatten(0, 1).double()
        mu = a.mean(0)
        a = a - mu
        gram = a.T @ a / len(a)
        gram.diagonal().add_(0.005)
        root = torch.linalg.cholesky(gram)
        c = torch.linalg.solve_triangular(root, a.T @ labels / len(a), upper=False)
        val, vec = torch.linalg.eigh(c @ c.T)
        rot = torch.linalg.qr(torch.randn(24, 24, generator=g, dtype=torch.double)).Q
        top = vec.flip(1)[:, :24]
        top = top * torch.sign(top[top.abs().argmax(0), torch.arange(24)])
        w = torch.linalg.solve_triangular(root.T, top @ rot, upper=True)
        defect = float((w.T @ gram @ w - torch.eye(24)).abs().max())
        assert defect < 1e-7
        gain = 0.65 if net.code == "lif" else 0.30
        w = w * gain
        l.weight.copy_(w.T)
        l.bias.copy_(-mu @ w)
        x = torch.cat([net.stage(l, b) for b in x.split(256)])
        history.append(dict(retained=float(val[-24:].sum() / val.sum()), defect=defect))
    for key in KEYS:
        sl = SL[key]
        take = m[:, 0, sl.start] > 0
        a = x[take].flatten(0, 1).double()
        b = y[take, :, sl].flatten(0, 1).double()
        w, bias = ridge(a, b)
        net.head.weight[sl].copy_(w.T)
        net.head.bias[sl].copy_(bias)
    return history


def bp(net, data, seed, epochs):
    x, y, m = data
    gen = torch.Generator().manual_seed(seed + 3131)
    opt = torch.optim.AdamW(net.parameters(), lr=0.003)
    history = []
    net.train()
    for _ in range(epochs):
        total = 0.0
        for j in torch.randperm(len(x), generator=gen).split(128):
            opt.zero_grad(set_to_none=True)
            err = net(x[j]) - y[j]
            loss = (m[j] * err.square()).sum(-1).mean()
            loss.backward()
            opt.step()
            total += float(loss.detach()) * len(j)
        history.append(total / len(x))
    assert np.isfinite(history).all()
    return history


def average(score, speakers):
    # Preserve per-person statistics and equal-person weighting.
    return torch.stack([score[speakers == s].mean(0) for s in speakers.unique()])


@torch.no_grad()
def predict(net, items):
    net.eval()
    warm = items[1][0]

    def apply(z):
        return torch.cat([net(x) for x in z.split(256)])

    def test(a, k):
        x, y = pair(a, k)
        return apply(x)[:, :, SL[k[-1]]].double(), y.double()

    x = pair(warm, TRAIN[2])[0][:8]
    v = net(x)
    checks = []
    for i in range(1, 8):
        x0 = x.clone()
        x0[:, i:] += 1
        checks.append(float((net(x0)[:, :i] - v[:, :i]).abs().max()))
    assert max(checks) < 1e-4
    # One coefficient per output block, fitted on the validation actors only.
    start = cpu()
    stat = {k: [0.0, 0.0] for k in KEYS}
    for task in TRAIN:
        z, y = test(warm, task)
        stat[task[-1]][0] += float((z * y).sum())
        stat[task[-1]][1] += float(z.square().sum())
    scale = {k: min(1.0, max(0.0, u / v)) if v else 0.0 for k, (u, v) in stat.items()}
    validation = cpu() - start
    scores = {}
    for name, (a, s) in zip(("known", "novel", "transfer"), items[2:], strict=True):
        rows = {}
        for task in (TRAIN[:2] if name == "transfer" else TRAIN + TEST):
            start = cpu()
            z, y = test(a, task)
            tm = cpu() - start
            err = torch.stack(
                [
                    y.square().mean((1, 2)),
                    (z - y).square().mean((1, 2)),
                    (scale[task[-1]] * z - y).square().mean((1, 2)),
                ],
                1,
            )
            evals = average(err, s)
            assert torch.isfinite(evals).all() and (evals[:, 0] > 0).all()
            rows[task] = dict(error=evals.mean(0).tolist(), pred=digest(z), cpu=tm)
        scores[name] = rows
    return dict(checks=checks, stat=stat, scale=scale, validation=validation, scores=scores)


def network(tag, seed):
    return Model(tag.split("_", 1)[-1], seed)


def train(net, tag, material, seed, warm=False):
    if tag.startswith("bp_"):
        return bp(net, material, seed, 1 if warm else 12)
    return write(net, material, seed)


def save(net, path):
    arrays = {k: v.detach().numpy() for k, v in net.state_dict().items()}
    np.savez(path, **arrays)
    return sha256(
        b"".join(k.encode() + b"\0" + arrays[k].tobytes() for k in sorted(arrays))
    ).hexdigest()


def study(folder, i):
    items, hashes, mu = load(folder)
    seed = SEEDS[i]
    start = cpu()
    material = batch(items[0][0])
    prepare = cpu() - start
    start = cpu()
    warm = batch({k: v[:24] for k, v in items[0][0].items()})
    for tag in RUNS:
        train(network(tag, seed), tag, warm, seed, True)
    preheat = cpu() - start
    results = {}
    order = list(RUNS)
    random.Random(91718 + seed).shuffle(order)
    models = folder / "modal_models"
    models.mkdir(exist_ok=True)
    print(i, "ready", prepare, preheat, flush=True)
    for tag in order:
        start = cpu()
        net = network(tag, seed)
        history = train(net, tag, material, seed)
        elapsed = cpu() - start
        n = sum(v.numel() for v in net.parameters())
        sig = save(net, models / f"{i}_{tag}.npz")
        score = predict(net, items)
        results[tag] = dict(cpu=elapsed, parameters=n, history=history, model=sig, **score)
        e = score["scores"]["novel"]
        print(
            i,
            tag,
            n,
            round(elapsed, 4),
            round(100 * np.mean([1 - e[k]["error"][2] / e[k]["error"][0] for k in TRAIN]), 4),
            flush=True,
        )
    doc = dict(
        index=i,
        seed=seed,
        prepare=prepare,
        warmup=preheat,
        mean={k: digest(v) for k, v in mu.items()},
        inputs=hashes,
        people=[s.unique().tolist() for _, s in items],
        order=order,
        results=results,
    )
    (folder / f"restart_modal_{i}.json").write_text(
        json.dumps(doc, separators=(",", ":"), allow_nan=False) + "\n"
    )


def setup():
    torch.set_num_threads(1)
    torch.backends.mha.set_fastpath_enabled(False)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("index", type=int, choices=range(5))
    args = p.parse_args()
    setup()
    study(args.folder, args.index)
