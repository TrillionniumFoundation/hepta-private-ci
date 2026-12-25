"""Masked speech-feature completion and actor/script-matched retrieval on CREMA-D."""

import argparse
import copy
import csv
import sys
from time import perf_counter

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from study import recurrent, ridge


def split_views(data, names, unmasked=False):
    groups = data["group"]
    if np.bincount(groups).tolist() not in (
        [1008, 144, 288, 96],
        [1008, 144, 396, 126],
    ):
        raise ValueError("expected pinned CREMA-D panel")
    actors = [set(data["actor"][groups == i]) for i in range(4)]
    if (
        actors[0] & actors[1]
        or actors[0] & actors[2]
        or actors[1] & actors[2]
        or actors[2] != actors[3]
    ):
        raise ValueError("actor overlap")
    for g in range(4):
        ids = groups == g
        assert (np.ptp(data["actor"][ids].reshape(-1, 6), axis=1) == 0).all()
        assert (data["target"][ids].reshape(-1, 6) == np.arange(6)).all()

    def standardized(features):
        fit = features[groups == 0]
        centered = features - fit.mean(axis=0)
        sd = (centered[groups == 0] ** 2).mean(axis=(0, 1)) ** 0.5
        if unmasked:
            return centered / np.maximum(sd, 1e-5)
        # A letter absent throughout training cannot have a learned response.
        return np.divide(centered, sd, out=np.zeros_like(centered), where=sd >= 1e-5)

    x = np.concatenate([standardized(data[k]) for k in names], axis=-1)
    y = standardized(data["audio"])
    return [
        (
            torch.from_numpy(x[groups == k]).double(),
            torch.from_numpy(y[groups == k]).double(),
        )
        for k in range(4)
    ]


class Predictor(nn.Module):
    def __init__(self, channels, mode):
        super().__init__()
        self.mode = mode
        width = 24 if mode != "transformer" else 14
        self.input = nn.Linear(channels, width)
        if mode == "transformer":
            self.pos = nn.Parameter(torch.randn(8, 1, width) * 0.1)
            self.block = nn.TransformerEncoderLayer(
                width, 2, 24, norm_first=True, dropout=0.0, activation="gelu"
            )
        self.out = nn.Linear(width, 36)

    def encode(self, x):
        h = self.input(x.transpose(0, 1))
        if self.mode == "transformer":
            z = self.block(h + self.pos)
        elif self.mode == "static":
            z = torch.cat([recurrent(v[None], "dual") for v in h.unbind()])
        else:
            z = recurrent(h, self.mode)
        return z.transpose(0, 1)

    def forward(self, x):
        return self.out(self.encode(x))


@torch.no_grad()
def direct(model, train):
    x, y = train
    u, t = x.flatten(0, 1), y.flatten(0, 1)
    # Leading response directions of an affine ridge fit; average training moments only.
    w, b = ridge(u, t, 0.15)
    _, _, vh = torch.linalg.svd(u @ w + b, full_matrices=False)
    d = vh[:24].T
    projected = w @ d
    scale = 0.4 / (u @ projected).std(0, unbiased=False).clamp_min(1.0e-5)
    model.input.weight.copy_((projected * scale).T)
    model.input.bias.copy_((b @ d) * scale)
    z = model.encode(x).flatten(0, 1)
    sd = z.std(0, unbiased=False).clamp_min(0.05)
    w, b = ridge(z / sd, t, 0.1)
    model.out.weight.copy_((w / sd[:, None]).T)
    model.out.bias.copy_(b)


@torch.no_grad()
def evaluate(pred, y, n=6):
    # Compare only the six performances of a single line by the same actor.
    def scores(z):
        g = z.reshape(-1, n, 8 * 36)
        return F.normalize(g - g.mean(1, keepdim=True), dim=2, eps=1e-9)

    s = scores(pred) @ scores(y).transpose(1, 2)

    def paired(m):
        # Fractional credit for ties. Constant predictions receive exactly chance.
        ties = m >= m.amax(-1, keepdim=True) - 1.0e-10
        return (ties.diagonal(dim1=1, dim2=2) / ties.sum(-1).double()).mean().item()

    return dict(
        skill=float(1 - (pred - y).square().mean() / y.square().mean()),
        to_audio=paired(s),
        from_audio=paired(s.transpose(1, 2)),
    )


def run(parts, mode, method, seed, by_actor=None, intensity=None):
    torch.manual_seed(seed)
    (x, y), (vx, vy), seen, novel = parts
    start = perf_counter()
    if mode == "linear":
        w, b = ridge(x.flatten(0, 1), y.flatten(0, 1), 0.15)

        def model(u):
            return u @ w + b

        count = w.numel() + b.numel()
        epoch = 0
    else:
        model = Predictor(x.shape[-1], mode).double()
        count = sum(p.numel() for p in model.parameters())
        if method == "write":
            direct(model, (x, y))
            epoch = 0
        else:
            opt = torch.optim.AdamW(model.parameters(), lr=0.003, weight_decay=0.001)
            gen = torch.Generator().manual_seed(seed + 1)
            best = None
            for step in range(1, 21):
                for ids in torch.randperm(len(x), generator=gen).split(96):
                    opt.zero_grad(set_to_none=True)
                    F.mse_loss(model(x[ids]), y[ids]).backward()
                    torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                    opt.step()
                with torch.no_grad():
                    score = F.mse_loss(model(vx), vy).item()
                    if best is None or score < best[0]:
                        best = (score, step, copy.deepcopy(model.state_dict()))
            epoch = best[1]
            model.load_state_dict(best[2])
    elapsed = perf_counter() - start
    out = dict(
        mode=mode,
        method=method,
        seed=seed,
        parameters=count,
        epoch=epoch,
        seconds=elapsed,
    )
    with torch.no_grad():
        for name, (x, y) in zip(("known", "novel"), [seen, novel], strict=True):
            pred = model(x)
            out.update({name + "_" + k: v for k, v in evaluate(pred, y).items()})
            if by_actor is not None and name == "novel":
                ids, log, views = by_actor
                for index, actor in enumerate(np.unique(ids)):
                    use = ids == actor
                    log.writerow(
                        [views, mode, seed, index, evaluate(pred[use], y[use])["skill"]]
                    )
        if intensity is not None:
            u, v = intensity
            out.update(
                {"ieo_" + k: value for k, value in evaluate(model(u), v, 3).items()}
            )
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("panel")
    p.add_argument("seed", type=int)
    p.add_argument("--unmasked", action="store_true")
    p.add_argument("--extra")
    p.add_argument("--actors")
    a = p.parse_args()
    torch.set_num_threads(1)
    writer = None
    actor_out = open(a.actors, "w", newline="") if a.actors else None
    if actor_out:
        log = csv.writer(actor_out, lineterminator="\n")
        log.writerow(["views", "mode", "seed", "actor", "skill"])
    with np.load(a.panel, allow_pickle=False) as panel:
        data = dict(panel)
        if a.extra:
            with np.load(a.extra, allow_pickle=False) as ext:
                assert not set(ext["actor"]) & set(panel["actor"])
                # For this pinned extraction the incomplete group starts the
                # reserved actor's novel rows. Its final six rows are TIE.
                idx = np.where((ext["actor"] == 1076) & (ext["group"] == 3))[0]
                assert len(idx) == 10 and ext["target"][idx].tolist() == [
                    0,
                    1,
                    2,
                    3,
                    0,
                    1,
                    2,
                    3,
                    4,
                    5,
                ]
                mask = np.ones(len(ext["group"]), dtype=bool)
                mask[idx[:4]] = False
                data = {
                    k: np.concatenate([panel[k][panel["group"] < 2], ext[k][mask]])
                    for k in panel
                }

        for names in [("motion", "still", "text"), ("motion",), ("still", "text")]:
            parts = split_views(data, names, a.unmasked)
            methods = [(m, "bp") for m in ("dual", "tanh", "lif", "transformer")]
            if a.seed == 41:
                methods += [
                    (m, "write")
                    for m in (
                        "linear",
                        "dual",
                        "no_put",
                        "no_call",
                        "no_reset",
                        "static",
                        "tanh",
                        "lif",
                    )
                ]
            for mode, method in methods:
                export = None
                if actor_out and method == "bp" and names[0] == "motion":
                    export = (data["actor"][data["group"] == 3], log, "+".join(names))
                row = run(parts, mode, method, a.seed, export)
                row["views"] = "+".join(names)
                if writer is None:
                    writer = csv.DictWriter(sys.stdout, list(row), lineterminator="\n")
                    writer.writeheader()
                writer.writerow(row)
                sys.stdout.flush()
    if actor_out:
        actor_out.close()
