"""Keep dual and fixed-price state paths separate. Shared hidden projection for all arms."""

import json
from pathlib import Path
import sys

import numpy as np
import torch
from torch.nn import functional as F

from gain import drive, encode
from study import ridge, recurrent
from shd import data, rank_scores


def banks(u):
    def pool(frames):
        return frames.unflatten(0, (8, 2)).mean(1).transpose(0, 1).flatten(1)

    yield "fixed", encode(u, 0.0, 0.5)
    yield "dual", encode(u, 1.0, 0.5)
    yield "higher", encode(2 * u, 0.0, 0.5)
    yield "lower", encode(0.5 * u, 0.0, 0.5)
    yield "static", pool(torch.cat([recurrent(v[None], "dual") for v in u.unbind()]))
    yield "ready", available(u)
    yield "tanh", pool(recurrent(u, "tanh"))
    yield "lif", pool(recurrent(u, "lif"))


def available(u):
    from cell import channels, GAIN, BIAS

    b = 0.5
    frames = []
    for v in u.unbind():
        c, _, f = channels(BIAS - v - GAIN * b)
        b = 0.25 * b + 0.75 * (3 * c + 4.5 + 4 * f) / 16
        frames.append(6 * (b - 0.375))
    return torch.stack(frames).unflatten(0, (8, 2)).mean(1).transpose(0, 1).flatten(1)


def assess(z, y, labels):
    sd = z[: len(y)].std(0, correction=0).clamp_min(0.05)
    w, b = ridge(z[: len(y)] / sd, y, 0.1)
    pred = F.linear(z[len(y) :], (w / sd[:, None]).T, b)
    a, l = rank_scores(pred, labels)
    return [a, -l], pred.argmax(1) == labels


def evaluate(a, b):
    x, y = a
    query, labels, groups = b
    hot = F.one_hot(y, 20).float()
    u = drive(x, hot, query)
    out = {}
    hits = {}
    for key, z in banks(u):
        if key == "fixed":
            base = z
        for m, v in [("one", z), ("pair", torch.cat((base, z), 1))]:
            rank, hit = assess(v, hot, labels)
            name = m + "_" + key
            out[name] = rank
            if groups is not None:
                score = [int(hit[groups == s].sum()) for s in (4, 5)]
                out[name] += score
                hits[name] = hit
    if groups is not None:
        new = (groups == 4) | (groups == 5)
        dual, higher = hits["pair_dual"], hits["pair_higher"]
        out["new_dual_only"] = int((new & dual & ~higher).sum())
        out["new_high_only"] = int((new & higher & ~dual).sum())
    return out


@torch.no_grad()
def experiment(path):
    torch.set_num_threads(1)
    data(path)
    with np.load(path, allow_pickle=False) as files:

        def load(part):
            return (
                torch.from_numpy(files[part + "_x"]).float().sqrt(),
                torch.from_numpy(files[part + "_y"]),
                torch.from_numpy(files[part + "_speaker"]),
            )

        x, y, s = load("train")
        test = load("test")
    cv = {}
    for held in s.unique():
        k = s == held
        cv[str(int(held))] = evaluate((x[~k], y[~k]), (x[k], y[k], None))
        print(int(held), "complete", file=sys.stderr, flush=True)
    means = {
        key: np.mean([row[key] for row in cv.values()], axis=0).tolist()
        for key in cv["0"]
    }
    selected = {
        name: min(
            [k for k in means if k.startswith(name + "_")],
            key=lambda k: (-means[k][0], means[k][1]),
        )
        for name in ("one", "pair")
    }
    old = json.loads(Path(__file__).with_name("gain.json").read_text())
    assert (
        means["one_dual"] == old["means"][10] and means["one_fixed"] == old["means"][0]
    )
    result = evaluate((x, y), test)
    check = {r["index"]: r["each"] for r in old["refit"]}
    assert result["one_dual"][2:] == check[10] and result["one_fixed"][2:] == check[0]
    return dict(cv=cv, means=means, selected=selected, refit=result)


if __name__ == "__main__":
    print(json.dumps(experiment(sys.argv[1]), separators=(",", ":"), allow_nan=False))
