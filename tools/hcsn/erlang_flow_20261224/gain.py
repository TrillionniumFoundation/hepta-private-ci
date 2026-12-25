"""Training-speaker cross validation of Put gain and a readout-scale diagnostic."""

import json
from pathlib import Path
import sys
import torch
from torch.nn import functional as F
import numpy as np

from cell import GAIN, BIAS, channels
from study import ridge
from shd import rank_scores, data

P0 = float(channels(torch.tensor(0.65, dtype=torch.double))[1])
BASE = [(g, p, 0.05) for p in (0.5, P0) for g in (0.0, 0.125, 0.25, 0.5, 0.75)] + [
    (1.0, 0.5, 0.05)
]
CHECK = [(0.0, 0.5, 1.0e-5), (0.0, P0, 1.0e-5), (1.0, 0.5, 1.0e-5)]


def drive(x, y, q):
    mu = x.mean((0, 1))
    sd = x.std((0, 1), correction=0).clamp_min(1.0e-4)
    x = (x - mu) / sd
    t = (torch.arange(16, dtype=x.dtype) + 0.5) * (torch.pi / 16)
    basis = torch.cos(t[:, None] * torch.arange(3))
    targets = (basis[:, None, :, None] * (y - y.mean(0))[None, :, None, :]).reshape(
        -1, 60
    )
    u = x.transpose(0, 1).flatten(0, 1)
    w, b = ridge(u, targets, 0.04)
    scale = 0.4 / (u @ w).std(0, correction=0).clamp_min(1.0e-5)
    return F.linear(
        torch.cat([x, (q - mu) / sd]).transpose(0, 1), (w * scale).T, b * scale
    )


def encode(u, g, p0):
    a = b = 0.5
    out = []
    for z in u.unbind(0):
        c, p, f = channels(BIAS - z - GAIN * b)
        if g != 1:
            p = p0 + g * (p - p0)
        j = a * f
        a = 0.5 + 0.5 * a - j
        b = 0.25 * b + 0.75 * (3 * c + 9 * p + 4 * j) / 16
        out.append(6 * (b - 0.375))
    return torch.stack(out).unflatten(0, (8, 2)).mean(1).transpose(0, 1).flatten(1)


def panel(x, y, xq, yq, arms):
    t = F.one_hot(y, 20).float()
    u = drive(x, t, xq)
    rows = []
    last = None
    for gain, base, floor in arms:
        if last != (gain, base):
            z = encode(u, gain, base)
            last = (gain, base)
        sig = z[: len(y)].std(0, correction=0)
        sd = sig.clamp_min(floor)
        w, b = ridge(z[: len(y)] / sd, t, 0.1)
        pred = F.linear(z[len(y) :], (w / sd[:, None]).T, b)
        a, l = rank_scores(pred, yq)
        rows.append(
            (
                dict(
                    gain=gain,
                    p0=base,
                    floor=floor,
                    clamped=int((sig < floor).sum()),
                    accuracy=a,
                    mse=-l,
                ),
                pred.argmax(1) == yq,
            )
        )
    return rows


@torch.no_grad()
def experiment(path):
    torch.set_num_threads(1)
    data(path)
    with np.load(path, allow_pickle=False) as files:
        x = torch.from_numpy(files["train_x"]).float().sqrt()
        group = torch.from_numpy(files["train_speaker"])
        y = torch.from_numpy(files["train_y"])
        xq = torch.from_numpy(files["test_x"]).float().sqrt()
        yq = torch.from_numpy(files["test_y"])
        testgroup = torch.from_numpy(files["test_speaker"])
    arms = BASE + CHECK
    cv = []
    for i in group.unique():
        valid = group == i
        rows = panel(x[~valid], y[~valid], x[valid], y[valid], arms)
        if i == 11:
            refs = {
                r["mode"]: r
                for r in map(
                    json.loads,
                    Path(__file__).with_name("shd.jsonl").read_text().splitlines(),
                )
                if r["method"] == "write"
            }
            for idx, kind in ((0, "no_put"), (10, "dual")):
                assert rows[idx][0]["accuracy"] == refs[kind]["valid"]
        cv.append(dict(speaker=int(i), n=int(valid.sum()), rows=[d for d, h in rows]))
        print("fold", int(i), "complete", file=sys.stderr, flush=True)
    means = [
        np.mean(
            [[v["rows"][i][k] for k in ("accuracy", "mse")] for v in cv], axis=0
        ).tolist()
        for i in range(len(arms))
    ]
    ix = min(range(len(BASE)), key=lambda i: (-means[i][0], means[i][1]))
    chosen = sorted(set([0, 5, 10, ix, 11, 12, 13]))
    results = panel(x, y, xq, yq, [arms[i] for i in chosen])
    out = []
    for idx, (record, hit) in zip(chosen, results, strict=True):
        pair = [int(hit[testgroup == i].sum()) for i in (4, 5)]
        record.update(index=idx, each=pair, new=sum(pair) / 1840)
        out.append(record)
    return dict(protocol=arms, cv=cv, means=means, selected=ix, refit=out)


if __name__ == "__main__":
    print(json.dumps(experiment(sys.argv[1]), separators=(",", ":"), allow_nan=False))
