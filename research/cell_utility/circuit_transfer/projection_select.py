"""Fit and select without requesting trajectories from the score partition."""
import json
from pathlib import Path
import sys

import numpy as np

import teachers as tr
from tiny_story import Network, Tokens
import projection as p
from projection_passages import PROTECT

HERE = Path(__file__).resolve().parent


def train_rows(study, target):
    rows = []
    for name in tr.NAMES:
        if name != target:
            pool = study.collect(name, 0, successful=True)
            rows.extend(sorted(pool, key=lambda r: r.sample)[:64])
    tr.require(len({s.sample for s in rows}) == 192, "training budget")
    return rows


def pref(item):
    local = item["protect"]
    qualified = local["changed"]*20 <= local["tokens"]
    return (0 if qualified else local["changed"], -item["calibration"],
            local["kl"] if qualified else 0, item["i"])


def choose(m, enc, protect, study, name, method, train, calib, rows):
    records = []
    for i, setting in enumerate(p.GRIDS[method]):
        d = p.fit(method, i, train, enc.u, protect.x)
        pred = calib.logits(d, enc.u).argmax(1)
        score = tr.mean(tr.metric(study, rows, pred))
        records.append(dict(i=i, setting=setting, calibration=float(score), sha256=p.digest(d),
                            norm=float(np.linalg.norm(d)), protect=p.movement(protect, m.unembed, d)))
    best = min(records, key=pref)
    return dict(selected=best["i"], eligible=pref(best)[0] == 0, grid=records)


def studies(root, m, t):
    for domain in ("airline", "retail"):
        study = tr.prepare(root, domain)
        enc = p.ActionEncoder(m, t, domain, study.actions)
        for target in tr.NAMES:
            yield domain+"_"+target, study, target, enc


def inputs(study, target, enc):
    train = train_rows(study, target)
    cal = study.collect(target, 1)
    a, b = enc.batch(train), enc.batch(cal)
    spec = dict(inputs=tr.prefix.root([r.sample for r in train]), distinct=len({r.x for r in train}),
                labels=enc.labels.tolist(), train=len(train), calibration=len(cal))
    return a, b, spec, cal


def selected(lock, key, spec, method, a, u, z):
    item = lock[key]
    tr.require(spec == item["data"], "training panel changed")
    i = item[method]["selected"]
    row = item[method]["grid"][i]
    tr.require(i == min(item[method]["grid"], key=pref)["i"], "selection")
    tr.require(tuple(row["setting"]) == p.GRIDS[method][i], "grid")
    d = p.fit(method, i, a, u, z)
    tr.require(p.digest(d) == row["sha256"], "different fitted matrix or floating environment")
    return d


def main(root, raw):
    m, t = Network(root), Tokens(root)
    protect = p.language(m, t, PROTECT)
    lock = {}
    for key, study, target, enc in studies(raw, m, t):
        a, b, spec, rows = inputs(study, target, enc)
        lock[key] = dict(data=spec)
        for method in p.GRIDS:
            lock[key][method] = choose(m, enc, protect, study, target, method, a, b, rows)
    print(json.dumps(lock, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main(*sys.argv[1:])
