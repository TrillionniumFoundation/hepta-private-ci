"""Optimize grid points using the training, calibration and anchor segments only."""
from fractions import Fraction
import json
import sys

import numpy as np

from projection_select import Network, Tokens, studies, inputs, p, tr, PROTECT, HERE, selected
import projection_ray as r

FAMILIES = ("direct", "bp", "contrast")


def default(family):
    return (2 if family == "contrast" else 1)*r.UNIT


def curve(a, enc, protect, family, i):
    z = protect.x
    if family == "contrast":
        return r.contrast(a, enc.u, z, *p.GRIDS["direct"][i])
    d = p.fit(family, i, a, enc.u, z)
    return np.zeros_like(d), d


def prefer(record, family):
    return (-Fraction(record["fraction"]), record["changed"],
            abs(record["grid"]-default(family)), record["grid"], record["i"])


def calibration(study, rows, pred):
    return tr.mean(tr.metric(study, rows, pred))


def paircheck(b, enc, study, rows, a, z, i, d):
    params = p.GRIDS["direct"][i]
    info, gd, cg = r.matched_objective(a, z, p.targets(a, enc.u), *params, d)
    pred = b.logits(d, enc.u).argmax(1)
    for name, v in (("direct", d), ("descent", gd), ("conjugate", cg)):
        y = b.logits(v, enc.u).argmax(1)
        info[name]["changed"] = int(np.sum(y != pred))
        info[name]["calibration"] = float(calibration(study, rows, y))
    return info


def choose(m, a, b, enc, protect, mass, study, rows, family, original):
    high = (32 if family == "contrast" else 4)*r.UNIT
    pts = []
    for i in range(8):
        base, step = curve(a, enc, protect, family, i)
        if family != "contrast":
            tr.require(p.digest(step) == original[family]["grid"][i]["sha256"], "baseline")
        else:
            np.testing.assert_allclose(base+2*step, p.fit("direct", i, a, enc.u, protect.x),
                                       atol=1.e-11, rtol=1.e-10)
        info = r.scan(m, b, enc.u, protect, mass, base, step, high, default(family))
        if info is not None:
            pts.append(dict(i=i, **info))
    if family == "contrast":
        zero = np.zeros_like(base)
        val = r.scan(m, b, enc.u, protect, mass, zero, zero, high, default(family))
        pts.append(dict(i=8, **val))
    point = min(pts, key=lambda v: prefer(v, family))
    delta = delta_for(point, a, enc, protect, family)
    actual = p.movement(protect, m.unembed, delta)
    macro = calibration(study, rows, b.logits(delta, enc.u).argmax(1))
    return dict(points=pts, winner=point["i"], grid=point["grid"], sha256=p.digest(delta),
                fraction=point["fraction"], calibration=float(macro), same=(
                    Fraction(point["fraction"]) == macro and actual["changed"] == point["changed"]),
                eligible=20*actual["changed"] <= actual["tokens"], protect=actual)


def delta_for(point, a, enc, protect, family):
    if point["i"] == 8:
        tr.require(family == "contrast", "fallback")
        return np.zeros((a.x.shape[1], a.h.shape[1]))
    base, step = curve(a, enc, protect, family, point["i"])
    return base + step*(point["grid"]/r.UNIT)


def main(root, raw):
    m, t = Network(root), Tokens(root)
    protect = p.language(m, t, PROTECT)
    lock = json.loads((HERE/"projection_lock.json").read_bytes())
    results = {}
    for key, study, target, enc in studies(raw, m, t):
        a, b, spec, rows = inputs(study, target, enc)
        mass = r.weights(study, rows)
        d = selected(lock, key, spec, "direct", a, enc.u, protect.x)
        test = paircheck(b, enc, study, rows, a, protect.x, lock[key]["direct"]["selected"], d)
        results[key] = dict(matched=test, data=spec)
        for family in FAMILIES:
            results[key][family] = choose(m, a, b, enc, protect, mass, study, rows, family, lock[key])
    print(json.dumps(results, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main(*sys.argv[1:])
