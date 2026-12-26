"""Reconcile every selected fixed-point prediction and optionally score locked transfer."""
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys

import numpy as np

from projection_ray_fit import (p, r, tr, studies, inputs, delta_for, curve, prefer, FAMILIES,
                                PROTECT, Network, Tokens, HERE)
from projection_select import train_rows
from projection_score import build, compare, stats
from projection_passages import TRANSFER


def check(batch, vectors, goal, base, slope, point, delta):
    z = (batch.h+batch.x @ base) @ vectors.T
    v = (batch.x @ slope) @ vectors.T
    b = np.rint(z*r.SCALE).astype(np.int64)
    a = np.rint(v*r.SCALE).astype(np.int64)
    fixed = (b*r.UNIT+a*point).argmax(1)
    full = batch.logits(delta, vectors).argmax(1)
    return dict(positions=len(goal), top_diff=int(np.sum(fixed != full)),
                success_diff=int(np.sum((fixed == goal) != (full == goal))))


def reconcile(lock, study, target, enc, protect, family, a, b, rows):
    point = min(lock["points"], key=lambda row: prefer(row, family))
    tr.require((lock["winner"], lock["grid"]) == (point["i"], point["grid"]), "wrong grid point")
    d = delta_for(point, a, enc, protect, family)
    tr.require(p.digest(d) == lock["sha256"], "matrix mismatch")
    if point["i"] == 8:
        base, step = d, d
    else:
        base, step = curve(a, enc, protect, family, point["i"])
    y = b.logits(d, enc.u).argmax(1)
    actual = tr.mean(tr.metric(study, rows, y))
    tr.require(float(actual) == lock["calibration"], "calibration changed")
    ref = (protect.h @ enc.net.unembed.T).argmax(1)
    return d, dict(calibration=check(b, enc.u, b.y, base, step, point["grid"], d),
                   anchor=check(protect, enc.net.unembed, ref, base, step, point["grid"], d),
                   rational_match=actual == Fraction(lock["fraction"]))


def run(root, raw, mode, tmp):
    tr.require(mode in ("reconcile", "score"), "mode")
    m, t = Network(root), Tokens(root)
    lock = json.loads((HERE/"projection_ray_lock.json").read_bytes())
    protect = p.language(m, t, PROTECT)
    if mode == "score":
        old = json.loads((HERE/"projection_score.json").read_bytes())
        checks = json.loads((HERE/"projection_ray_check.json").read_bytes())
        lang = p.language(m, t, TRANSFER)
        build(root, tmp)
    out = {}
    for key, study, target, enc in studies(raw, m, t):
        a, b, spec, cal = inputs(study, target, enc)
        tr.require(spec == lock[key]["data"], "study")
        rec = {}
        if mode == "score":
            train = train_rows(study, target)
            test = study.collect(target, 2)
            held = enc.batch(test)
        for family in FAMILIES:
            item = lock[key][family]
            d, recheck = reconcile(item, study, target, enc, protect, family, a, b, cal)
            if mode == "reconcile":
                rec[family] = recheck
            else:
                tr.require(recheck == checks[key][family], "new grid changes")
                score = stats(study, train, test, enc, a, held, m.unembed, lang, d)
                score["reference"] = compare(m, t, tmp, TRANSFER[2], d)
                score["protect_ok"] = item["eligible"]
                score["language_ok"] = 20*score["language"]["changed"] <= score["language"]["tokens"]
                parent = "bp" if family == "bp" else "direct"
                score["original_change"] = score["macro"]-old[key][parent]["macro"]
                rec[family] = score
        if mode == "score":
            for family in ("direct", "contrast"):
                rec[family]["against_bp"] = rec[family]["macro"]-rec["bp"]["macro"]
                rec[family]["against_ridge"] = rec[family]["macro"]-old[key]["ridge"]["macro"]
        out[key] = rec
    return out


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        data = run(*sys.argv[1:], Path(temp))
    print(json.dumps(data, sort_keys=True, indent=2, allow_nan=False))
