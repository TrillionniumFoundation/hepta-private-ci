"""Predict six conditional probabilities through five local affine contrasts."""

import argparse
from pathlib import Path
import json

import torch
from roll_heads import solve, factors, scale, kernel
from roll_cross import whole, division, warm
from roll_har import RIDGE, load, output, info
from roll_log import LogEncoder, log_pool
from roll_spatial import arrange

ARMS = ("roll", "tanh", "ssm", "noqueue", "raw")
LOCAL = ("group", "binary", "static_raw")


def sub(data, mask, target, n):
    """Cache standardization and class moments. Only the calibration indices enter the fit."""
    x, v, t = data
    mu, sd = scale(x)
    state = factors(((x - mu) / sd)[mask], target[mask].long(), n)

    def rule(r, holdout):
        w, b = solve(state, r)
        a = w / sd[:, None]
        c = b - mu @ a
        # Subtract the same affine function from all logits and omit the final column.
        A = (a[:, :-1] - a[:, [-1]]).float()
        B = (c[:-1] - c[-1]).float()
        scores = (t if holdout else v).float() @ A + B
        return torch.log_softmax(torch.cat([scores, torch.zeros_like(scores[:, :1])], 1), dim=1)

    return rule


def families(data, raw, y):
    move = y < 3
    idle = ~move
    top = sub(data, torch.ones_like(move), idle, 2)
    a = sub(data, move, y, 3)
    b = sub(data, idle, y - 3, 3)
    raw_b = sub(raw, idle, y - 3, 3)
    stairs = sub(data, move, y != 0, 2)
    direction = sub(data, (y == 1) | (y == 2), y == 2, 2)
    vertical = sub(data, idle, y == 5, 2)
    pose = sub(data, (y == 3) | (y == 4), y == 4, 2)

    def score(r, mode, holdout):
        parent = top(r, holdout)
        if mode == "binary":
            m = stairs(r, holdout)
            s = vertical(r, holdout)
            motion = torch.cat([m[:, 0:1], m[:, 1:] + direction(r, holdout)], 1)
            static = torch.cat([s[:, 0:1] + pose(r, holdout), s[:, 1:]], 1)
        elif mode in ("group", "static_raw"):
            motion = a(r, holdout)
            static = (b if mode == "group" else raw_b)(r, holdout)
        else:
            raise ValueError(mode)
        return torch.cat([parent[:, 0:1] + motion, parent[:, 1:] + static], 1)

    return score, top


def choose(predict, z, u):
    votes = [int((predict(r, False).argmax(1) == z).sum()) for r in RIDGE]
    r = RIDGE[votes.index(max(votes))]
    out = predict(r, True)
    error = float(out.logsumexp(1).abs().max())
    assert error < 1e-5
    return dict(penalty=r, validation=max(votes), choices=votes, log_mass=error, **info(out, u))


def dual(top, primary, raw, r, holdout):
    prob = top(r, holdout).double()
    move = torch.log_softmax(8 * primary[int(holdout)][:, :3], dim=1)
    static = torch.log_softmax(8 * raw[int(holdout)][:, 3:], dim=1)
    return torch.cat([prob[:, :1] + move, prob[:, 1:] + static], 1)


@torch.no_grad()
def test(index, data):
    (x, y), (v, z), (t, u) = data
    raw = [log_pool(w).double() for w in (x, v, t)]

    def scores(a, key):
        train, valid, test = a
        s = kernel(train, y, valid, z, test, u, return_scores=True)
        known = original[key]["kernel"]
        assert info(s[1], u)["guesses"] == known["guesses"]
        return s

    original = json.loads(Path(f"roll_heads_{index}.json").read_text())["rows"]
    raw_scores = scores(raw, "raw")
    runs = {}
    for name in ARMS:
        if name == "raw":
            f = raw
        else:
            model = LogEncoder(name)
            h, _, _ = arrange(model, x, y, 1)
            f = [log_pool(h).double()] + [output(model, p, features=True).double() for p in (v, t)]
            del h
        score, top = families(f, raw, y)
        records = {}
        for mode in LOCAL:
            records[mode] = choose(lambda r, k: score(r, mode, k), z, u)
        if name == "roll":
            main = scores(f, name)
            records["dual"] = choose(lambda r, k: dual(top, main, raw_scores, r, k), z, u)
        runs[name] = records
        print(index, name, [r["right"] for r in records.values()], flush=True)
    return dict(fold=index, runs=runs)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("indices", type=int, choices=range(11), nargs="+")
    args = p.parse_args()
    warm()
    corpus = whole()
    for k in args.indices:
        a = load()[:3] if k == 10 else division(corpus, k)[0]
        Path(f"roll_route_{k}.json").write_text(json.dumps(test(k, a), allow_nan=False) + "\n")
