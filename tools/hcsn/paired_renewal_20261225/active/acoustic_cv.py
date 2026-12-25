"""Speaker leave-one-out diagnostics. Only the training half of the SHD archive is loaded."""

from pathlib import Path
import sys, json, time
import torch
import torch.nn.functional as F
import numpy as np
from hear_search import load, change

TRANSFORMS = [
    "rate",
    "smooth",
    "contrast",
    "whiten",
    "track",
    "first",
    "local",
    "diff",
    "floor",
    "roll",
]
METHODS = [
    "prototype",
    "nearest",
    "vote15",
    "temp01",
    "temp03",
    "temp10",
    "ridge03",
    "ridge3",
]


def shifted(x, shift):
    n, t, d = x.shape
    u = torch.arange(d)[None] + shift[:, None]
    low = u.floor()
    a = (u - low)[:, None]
    i = low.long()[:, None].expand(n, t, d)
    return (1 - a) * torch.gather(x, 2, i.clamp(0, d - 1)) + a * torch.gather(
        x, 2, (i + 1).clamp(0, d - 1)
    )


def encode(x, name):
    if name in ["rate", "smooth"]:
        return change(x, name)
    z = change(x, "smooth")
    if name == "contrast":
        return z - z.mean(1, keepdim=True)
    if name == "whiten":
        return (z - z.mean(1, keepdim=True)) / (
            0.3 + z.std(1, keepdim=True, correction=0)
        )
    if name in ["track", "first"]:
        power = x.sum(1)
        if name == "track":
            bias = (power @ torch.arange(70, dtype=x.dtype)) / power.sum(1) - 50
        else:
            bias = power.argmax(1).float() - 60
        a = shifted(z, bias.clamp(-8, 8))
        return a - 0.5 * a.mean(1, keepdim=True)
    if name == "local":
        y = F.pad(z, (4, 4), mode="replicate")
        return z - 0.8 * F.avg_pool1d(y, 9, stride=1)
    if name == "diff":
        return z - 0.75 * F.pad(z[:, :-1], (0, 0, 1, 0))
    if name == "floor":
        a = z - z.amin(1, keepdim=True)
        return torch.log1p(2 * a)
    if name == "roll":
        a = z - 0.75 * z.mean(1, keepdim=True)
        return 0.5 * a + 0.25 * (
            shifted(a, torch.full((len(x),), 1.5))
            + shifted(a, torch.full((len(x),), -1.5))
        )
    raise ValueError(name)


def one(z, y, s, held):
    train = (s != 11) & (s != held)
    val = s == held
    x = z[train]
    v = z[val]
    target = y[val]
    c = F.one_hot(y[train], 20).float()
    mu = x.mean(0)
    x, v = F.normalize(x - mu), F.normalize(v - mu)
    centers = F.normalize(c.T @ x)
    pred = [(v @ centers.T).argmax(1)]
    out = [[] for _ in range(5)]
    for r in v.split(160):
        sim = r @ x.T
        j = sim.topk(15, dim=1).indices
        out[0].append(y[train][j[:, 0]])
        out[1].append(c[j].sum(1).argmax(1))
        for g, temp in enumerate([0.01, 0.03, 0.10], 2):
            out[g].append((torch.softmax(sim / temp, 1) @ c).argmax(1))
    pred.extend(torch.cat(a) for a in out)
    gram = x.T @ x
    cross = x.T @ c
    for r in [0.03, 3.0]:
        w = torch.linalg.solve(gram + r * torch.eye(len(gram)), cross)
        pred.append((v @ w).argmax(1))
    m = torch.stack(pred)
    conf = [torch.bincount(target * 20 + p, minlength=400) for p in m]
    return dict(
        held=int(held),
        n=len(target),
        correct=[int(v) for v in (m == target).sum(1)],
        recalls=[[int(q) for q in c.view(20, 20).diag()] for c in conf],
        labels=torch.bincount(target, minlength=20).tolist(),
    )


def main(path):
    torch.set_num_threads(1)
    (x, y, s), unseen = load(path, False)
    if unseen is not None:
        raise ValueError("test was loaded")
    held = sorted(set(s.tolist()) - {11})
    result = dict(speakers=held, methods=METHODS, records={})
    selection = []
    for k in TRANSFORMS:
        start = time.perf_counter()
        z = encode(x, k).flatten(1)
        reports = [one(z, y, s, a) for a in held]
        avg = np.mean([np.array(row["correct"]) / row["n"] for row in reports], 0)
        chosen = int(avg.argmax())
        selection.append((avg[chosen], k, chosen))
        result["records"][k] = dict(
            folds=reports, avg=avg.tolist(), seconds=time.perf_counter() - start
        )
        print(k, METHODS[chosen], avg[chosen], flush=True)
    best = max(selection, key=lambda x: x[0])
    result["selected"] = [best[1], METHODS[best[2]], best[0]]
    Path("acoustic_choice.json").write_text(json.dumps(result["selected"]) + "\n")
    for k in TRANSFORMS:
        heldrow = one(encode(x, k).flatten(1), y, s, 11)
        result["records"][k]["eleven"] = heldrow
        print(k, heldrow["correct"], flush=True)
    return result


if __name__ == "__main__":
    Path("acoustic_cv.json").write_text(
        json.dumps(main(sys.argv[1]), allow_nan=False, separators=(",", ":")) + "\n"
    )
