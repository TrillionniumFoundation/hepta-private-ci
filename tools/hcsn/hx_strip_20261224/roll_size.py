"""Small affine contrasts on raw or squared coordinates and a matched two-kernel control."""

import argparse
import json
from pathlib import Path

import torch

from roll_cross import warm, whole, division
from roll_log import log_pool, LogEncoder
from roll_har import load, output, info, RIDGE
from roll_spatial import arrange
from roll_heads import kernel, scale, solve, factors
from roll_route import choose, dual, sub

ARMS = ("roll", "raw", "tanh", "ssm", "noqueue", "linearized", "lif")
DESIGNS = {"linear": (1, 1), "square": (2, 1), "static": (1, 2), "full": (2, 2)}


def lift(x, degree):
    return torch.cat([x, x.square()], 1) if degree == 2 else x


def contrast(x, subset, target, classes, degree):
    x = lift(x.double(), degree)
    mu, sd = scale(x)
    moments = factors(((x - mu) / sd)[subset], target[subset].long(), classes)
    outputs = []
    for r in RIDGE:
        w, b = solve(moments, r)
        w = w / sd[:, None]
        b = b - mu @ w
        a = w[:, :-1] - w[:, [-1]]
        c = b[:-1] - b[-1]
        outputs.append((a.T.contiguous().float(), c.float()))
    return outputs


def apply(weights, x, degree):
    a, b = weights
    s = torch.nn.functional.linear(lift(x.double(), degree).float(), a, b)
    return torch.log_softmax(torch.cat([s, torch.zeros_like(s[:, :1])], 1), 1)


def joint(root, motion, static):
    return torch.cat([root[:, 0:1] + motion, root[:, 1:] + static], 1)


def heads(f, raw, y, degrees=(1, 2)):
    g = y >= 3
    root = contrast(f, torch.ones_like(g), g, 2, 1)
    a = {k: contrast(f, ~g, y, 3, k) for k in degrees}
    b = {k: contrast(raw, g, y - 3, 3, k) for k in degrees}
    return root, a, b


def pick(models, f, raw, z, design, independent=False):
    p, q = DESIGNS[design]
    root, a, b = models
    parts = (root, a[p], b[q])
    g = z >= 3
    votes = []
    partial = []
    for h, m, s in zip(*parts):
        top = apply(h, f, 1)
        first = apply(m, f, p)
        second = apply(s, raw, q)
        votes.append(int((joint(top, first, second).argmax(1) == z).sum()))
        partial.append(
            [
                int((top.argmax(1) == g.long()).sum()),
                int((first[~g].argmax(1) == z[~g]).sum()),
                int((second[g].argmax(1) == z[g] - 3).sum()),
            ]
        )
    indices = (
        torch.tensor(partial).argmax(0).tolist() if independent else [votes.index(max(votes))] * 3
    )
    selected = tuple(c[i] for c, i in zip(parts, indices))
    valid = predict(selected, f, raw, design)
    meta = dict(
        validation=int((valid.argmax(1) == z).sum()),
        choices=votes,
        indices=indices,
        local=partial,
        coefficients=sum(w.numel() + b.numel() for w, b in selected),
    )
    return selected, meta


def predict(weights, f, raw, design):
    p, q = DESIGNS[design]
    h, a, b = weights
    return joint(apply(h, f, 1), apply(a, f, p), apply(b, raw, q))


@torch.no_grad()
def test(k, data):
    (x, y), (v, z), (t, u) = data
    raw = [log_pool(j).double() for j in (x, v, t)]

    def scores(f):
        return kernel(f[0], y, f[1], z, f[2], u, return_scores=True)

    reference = scores(raw)
    old = json.loads(Path(f"roll_route_{k}.json").read_text())["runs"]
    runs = {}
    for arm in ARMS:
        if arm == "raw":
            f = raw
        else:
            model = LogEncoder(arm)
            h, _, _ = arrange(model, x, y, 1)
            f = [log_pool(h).double()] + [output(model, j, features=True).double() for j in (v, t)]
            del h
        primary = scores(f) if arm != "raw" else reference
        top = sub(f, torch.ones_like(y, dtype=torch.bool), y >= 3, 2)
        result = {
            "kernel": choose(lambda r, holdout: dual(top, primary, reference, r, holdout), z, u)
        }
        if arm == "roll":
            assert old[arm]["dual"] == result["kernel"]
        fits = heads(f[0], raw[0], y)
        for design in DESIGNS:
            for local in (False, True):
                params, meta = pick(fits, f[1], raw[1], z, design, local)
                out = predict(params, f[2], raw[2], design)
                tag = design + ("_local" if local else "")
                result[tag] = dict(**meta, **info(out, u))
        if arm in old:
            assert old[arm]["static_raw"]["guesses"] == result["linear"]["guesses"]
        print(k, arm, [r["right"] for r in result.values()], flush=True)
        runs[arm] = result
    return dict(fold=k, runs=runs)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("indices", type=int, nargs="+", choices=range(11))
    args = p.parse_args()
    warm()
    corpus = whole()
    for k in args.indices:
        split = load()[:3] if k == 10 else division(corpus, k)[0]
        Path(f"roll_size_{k}.json").write_text(json.dumps(test(k, split), allow_nan=False) + "\n")
