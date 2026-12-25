"""Fixed-clock spike task. Time permutation, original split and disjoint test speakers."""

import copy
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from study import recurrent, ridge
from matched import substitute


def rank_scores(pred, labels):
    mse = (pred - F.one_hot(labels, 20)).square().mean()
    return float((pred.argmax(1) == labels).double().mean()), -float(mse)


def data(path):
    with np.load(path, allow_pickle=False) as archive:
        d = dict(archive)
    info = json.loads(Path(__file__).with_name("spikes.json").read_text())
    for split in info:
        for name, key in [("x", "count"), ("y", "labels"), ("speaker", "speaker")]:
            if (
                hashlib.sha256(d[split + "_" + name].tobytes()).hexdigest()
                != info[split][key + "_sha256"]
            ):
                raise ValueError("SHD panel changed")
    use = d["train_speaker"] != 11
    assert use.sum() == 7158 and len(d["test_y"]) == 2264
    groups = torch.from_numpy(d["test_speaker"])
    assert not {4, 5}.intersection(d["train_speaker"])
    a, b = [torch.from_numpy(d[k + "_x"]).float() for k in ("train", "test")]
    y, z = [torch.from_numpy(d[k + "_y"]) for k in ("train", "test")]

    def standard(x, xt):
        dims = tuple(range(x.ndim - 1))
        mu = x[use].mean(dims)
        sd = x[use].std(dims, correction=0).clamp_min(1.0e-4)
        return (x - mu) / sd, (xt - mu) / sd

    total = standard(a.sum(1).sqrt(), b.sum(1).sqrt())
    x, xt = standard(a.sqrt(), b.sqrt())
    return (
        [(x[use], y[use]), (x[~use], y[~use]), (xt, z)],
        groups,
        (total[0][use], total[1]),
    )


class Speech(nn.Module):
    def __init__(self, mode):
        super().__init__()
        self.mode = mode
        size = 32 if mode == "transformer" else 60
        self.proj = nn.Linear(70, size)
        if mode == "transformer":
            self.pos = nn.Parameter(torch.randn(16, 1, size) * 0.2)
            self.block = nn.TransformerEncoderLayer(
                size, 4, 35, dropout=0.0, activation="gelu", norm_first=True
            )
        self.head = nn.Linear(size * 8, 20)

    def encode(self, x):
        z = self.proj(x.transpose(0, 1))
        if self.mode == "transformer":
            h = self.block(z + self.pos)
        elif self.mode == "linear":
            h = z
        elif self.mode == "static":
            h = torch.cat([recurrent(v[None], "dual") for v in z.unbind()])
        elif self.mode == "logistic":
            h = substitute(z)
        else:
            h = recurrent(z, self.mode)
        return h.unflatten(0, (8, 2)).mean(1).transpose(0, 1).flatten(1)

    def forward(self, x):
        return self.head(self.encode(x))


@torch.no_grad()
def write(net, x, y):
    t = (torch.arange(16, dtype=x.dtype) + 0.5) * (torch.pi / 16)
    basis = torch.cos(t[:, None] * torch.arange(3))
    code = (basis[:, None, :, None] * (y - y.mean(0))[None, :, None, :]).reshape(-1, 60)
    u = x.transpose(0, 1).flatten(0, 1)
    w, b = ridge(u, code, 0.04)
    scale = 0.4 / (u @ w).std(0, correction=0).clamp_min(1.0e-5)
    net.proj.weight.copy_((w * scale).T)
    net.proj.bias.copy_(b * scale)
    z = net.encode(x)
    sd = z.std(0, correction=0).clamp_min(0.05)
    w, b = ridge(z / sd, y, 0.1)
    net.head.weight.copy_((w / sd[:, None]).T)
    net.head.bias.copy_(b)


def train(net, parts, seed):
    (x, y), (v, l), _ = parts
    target = F.one_hot(y, 20).float()
    if seed == 0:
        write(net, x, target)
        return 0
    opt = torch.optim.AdamW(net.parameters(), lr=0.003, weight_decay=0.001)
    rng = torch.Generator().manual_seed(seed + 500)
    best = None
    for i in range(1, 9):
        for batch in torch.randperm(len(x), generator=rng).split(512):
            opt.zero_grad(set_to_none=True)
            F.mse_loss(net(x[batch]), target[batch]).backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step()
        with torch.no_grad():
            score = rank_scores(net(v), l)
            if best is None or score > best[0]:
                best = score, i, copy.deepcopy(net.state_dict())
    net.load_state_dict(best[2])
    return best[1]


def experiment(path):
    torch.set_num_threads(1)
    parts, group, (cnt_train, cnt_test) = data(path)
    xt, yt = parts[2]
    rng = np.random.default_rng(311)
    perm = torch.from_numpy(np.stack([rng.permutation(16) for _ in range(len(xt))]))
    shuffled = xt[torch.arange(len(xt))[:, None], perm]
    unseen = (group == 4) | (group == 5)
    masks = {
        "official": torch.ones_like(unseen),
        "new": unseen,
        "first": group == 4,
        "second": group == 5,
    }
    assert [int(v.sum()) for v in masks.values()] == [2264, 1840, 900, 940]

    def scores(hit, mixed):
        out = {k: int(hit[m].sum()) for k, m in masks.items()}
        out["shuffled_new"] = int(mixed[unseen].sum())
        out["direct_only_new"] = int((direct & ~hit & unseen).sum())
        out["other_only_new"] = int((~direct & hit & unseen).sum())
        return out

    arms = [
        (m, 0)
        for m in (
            "dual",
            "static",
            "lif",
            "tanh",
            "no_call",
            "no_put",
            "no_reset",
            "logistic",
            "linear",
        )
    ]
    arms += [
        (m, i) for i in (701, 702, 703) for m in ("dual", "tanh", "lif", "transformer")
    ]
    for mode, seed in arms:
        torch.manual_seed(seed)
        net = Speech(mode)
        epoch = train(net, parts, seed)
        with torch.no_grad():
            hit = net(xt).argmax(1) == yt
            mixed = net(shuffled).argmax(1) == yt
            if mode == "dual" and seed == 0:
                direct = hit
            valid = rank_scores(net(parts[1][0]), parts[1][1])[0]
            yield dict(
                mode=mode,
                method="bp" if seed else "write",
                seed=seed,
                epoch=epoch,
                parameters=sum(p.numel() for p in net.parameters()),
                valid=valid,
                **scores(hit, mixed),
            )
    w, b = ridge(cnt_train, F.one_hot(parts[0][1], 20).float(), 0.1)
    hit = (cnt_test @ w + b).argmax(1) == yt
    yield dict(
        mode="total",
        method="write",
        seed=0,
        epoch=0,
        parameters=w.numel() + b.numel(),
        valid=None,
        **scores(hit, hit),
    )


if __name__ == "__main__":
    for r in experiment(sys.argv[1]):
        print(json.dumps(r, allow_nan=False), flush=True)
