"""Estimate a pilot class mixture from within-batch score dispersion."""

from time import process_time as cpu
import argparse
import json
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
import nominal_shift as sh
import nominal_pilot as p

OPTIONS = ("base", "variance", "raw", "winner", "known")
PATHS = ("readout", "cascade")


def train(score, y):
    z = score.double()
    design = F.one_hot(y, 20).double()
    count = design.sum(0)
    centers = design.T @ z / count[:, None]
    # For row scores, (center_i - center_0) @ R = e_i - e_0.
    contrast = centers[1:] - centers[0]
    eye = torch.eye(20, dtype=torch.double)
    proj = torch.linalg.pinv(contrast) @ (eye[1:] - eye[0])
    t = (z - design @ centers) @ proj
    prior = count / len(z)
    variance = (design.T @ t.square()) / (count[:, None] - 1)
    diff = float(abs(contrast @ proj - (eye[1:] - eye[0])).max())
    assert diff < 1e-8 and count.min() > 1
    params = (centers, prior, proj, prior @ variance)
    return params, dict(
        residual=diff,
        condition=float(torch.linalg.cond(contrast)),
        max_noise=float(params[-1].max()),
        mean_noise=float(params[-1].mean()),
    )


def invert(v):
    root = 0.5 - (0.25 - v.clamp(0, 0.25)).sqrt()
    pick = root / root.sum().clamp_min(1e-15)
    return pick if root.sum() > 1e-15 else torch.ones_like(root) / len(root)


def estimate(model, score):
    """No label, speaker ID, test recording, or selection metadata."""
    _, prior, proj, noise = model
    z = score.double()
    v = ((z - z.mean(0)) @ proj).square().mean(0)
    n = len(score)
    adj = v - noise * ((n - 1.0) / n)
    start = cpu()
    fixed = invert(adj)
    dt = cpu() - start
    return dict(
        base=prior,
        variance=fixed,
        raw=invert(v),
        winner=F.one_hot(score.argmax(1), 20).double().mean(0),
    ), dict(negatives=int((adj < 0).sum()), large=int((adj > 0.25).sum()), inversion=dt)


def edits(net, pilot, model):
    """Prepare the outcomes without accessing even the pilot proportions."""
    start = cpu()
    location = p.transform(p.front(net), pilot, "location")[0]
    first = cpu() - start
    params = {}
    for name in PATHS:
        stage = location if name == "cascade" else (None, None, None)
        start = cpu()
        with p.patch(net, stage):
            score = net(pilot).double()
        right = cpu() - start + (first if name == "cascade" else 0.0)
        start = cpu()
        values, report = estimate(model, score)
        report["cost"] = cpu() - start + right
        params[name] = (values, score.mean(0), report)
    return params, location


def prediction(base, labels, net, centers, prob, average):
    bias = (
        net.head.bias.double() + (prob @ centers - average) * (sh.COUNT / (sh.COUNT + 16.0))
    ).float()
    pred = (base.double() + (bias.double() - net.head.bias.double())).argmax(-1)
    return int((pred == labels).sum())


def assess(query_scores, query_labels, net, params, centers, composition, old):
    """Use a separate known-proportion arm for diagnosis only."""
    outputs = {}
    for name in PATHS:
        guess, average, info = params[name]
        assert set(guess) == set(OPTIONS[:-1])
        scores = query_scores[name]
        result = {}
        for key, prob in {**guess, "known": composition}.items():
            assert prob.min() >= 0 and abs(prob.sum() - 1.0) < 1e-8
            r = prediction(scores, query_labels, net, centers, prob, average)
            result[key] = dict(right=r, tv=float(0.5 * (prob - composition).abs().sum()))
        outputs[name] = dict(info=info, arms=result, original=old[name]["right"])
    return outputs


@torch.no_grad()
def run(root, out, split, i):
    torch.set_num_threads(1)
    x, y, _, e, z, h = sh.pack(root, split, i)
    people = [4, 5] if split == "official" else h.unique().tolist()
    doc = dict(index=i, split=split, models={})
    control = json.loads((out / f"nominal_shift_{split}_{i}.json").read_text())
    for k in sh.KEYS:
        net, _ = sh.load(out, split, i, k)
        snapshot = [a.clone() for a in net.parameters()]
        net(x[:32])
        start = cpu()
        score = torch.cat([net(b) for b in x.split(256)])
        model, meta = train(score, y)
        meta["cost"] = cpu() - start
        rows = []
        for seed in p.SEEDS:
            for person, (pool, query) in zip(people, p.partitions(h, people, seed)):
                q = e[query]
                history = control["models"][k][len(rows)]
                assert (person, seed, len(q)) == tuple(
                    history[key] for key in ("person", "seed", "count")
                )
                base = torch.cat([net(t) for t in q.split(256)])
                cases = {}
                for name, values in sh.SCENES.items():
                    ids, amount = sh.draw(pool, z, values)
                    prior = history["cases"][name]
                    assert amount == prior["count"]
                    params, first = edits(net, e[ids], model)
                    with p.patch(net, first):
                        adjusted = torch.cat([net(t) for t in q.split(256)])
                    fixed = dict(readout=base, cascade=adjusted)
                    composition = F.one_hot(z[ids], 20).double().mean(0)
                    cases[name] = assess(
                        fixed, z[query], net, params, model[0], composition, prior["results"]
                    )
                rows.append(dict(person=person, seed=seed, count=len(query), cases=cases))
                assert all(torch.equal(a, b) for a, b in zip(snapshot, net.parameters()))
        doc["models"][k] = dict(meta=meta, rows=rows)
        print(
            split,
            i,
            k,
            meta,
            [sum(r["cases"]["head"]["readout"]["arms"][j]["right"] for r in rows) for j in OPTIONS],
            flush=True,
        )
    (out / f"nominal_cov_{split}_{i}.json").write_text(
        json.dumps(doc, allow_nan=False, separators=(",", ":")) + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("split", choices=("official", "fold"))
    parser.add_argument("index", type=int, choices=range(5))
    a = parser.parse_args()
    run(a.root, a.out, a.split, a.index)
