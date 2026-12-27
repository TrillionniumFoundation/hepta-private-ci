"""Exact external error mixtures for prior plans and jointly refitted plans."""
import json
import os
from pathlib import Path
import numpy as np
from av_data import digest, dump
from av_opt import ETA
from clock_opt import at_clock
from dates_opt import Allocation
from dates_data import test_data
from dates_eval import PANELS, measure
from noisy_opt import combine, channel
from noisy_fit import GRID, name
from hint_fit import checked
from resource_opt import aggregate, require


def panel(root, key, archive, frozen, lock, info):
    label, data, _, pred, target = test_data(root, key, info, lock)
    previous = archive["groups"][key]
    reference = np.asarray(previous["reference"])
    old = np.stack([previous["states"][m]["ce"] for m in ("7", "8")])
    scale = np.array(json.loads(Path("av-training.json").read_bytes())["scale"])
    p = Allocation(data, label, "fixed", "dist", "feedback")
    held = {}
    controls = {}
    for rate in (*GRID, frozen["common"][0]):
        tag = name(rate)
        choice = frozen["results"][label][tag]
        pair = checked(root/"error"/(label+"_"+tag+".npy"), choice)
        resp = [measure(p, a, pred, target, scale) for a in pair]
        stages = np.stack([r["stages"] for r, _, _ in resp])
        net = np.stack([u for _, u, _ in resp])
        values = combine(stages, rate)[0]
        kernel = channel(rate)
        joint = kernel[:, None, :]*data["w"][None, :, None]/4.
        v = aggregate(net.ravel(), joint.ravel(), ETA)[0]
        require(abs(at_clock(values, np.full(4, .25))-v) < 1.e-11, "mixture")
        fixed = combine(old, rate)[0]
        if rate == 0.:
            require(abs(stages-old).max() < 1.e-11, "exact baseline")
        controls[tag] = net
        held[tag] = dict(rate=rate, values=values.tolist(), stages=stages.tolist(),
                         minimum=min(values-reference), uniform=v, old_minimum=min(fixed-reference),
                         old_uniform=at_clock(fixed, np.full(4, .25)),
                         peak=max(q["peak"] for q, _, _ in resp),
                         worst_rounding=max(q["rounding"] for q, _, _ in resp))
    for tag, y in held.items():
        net = controls[tag]
        v = controls[name(0.)]
        mask = data["ids"]
        law = channel(y["rate"])[:, None, :]*data["w"][None, :, None]/4.
        def contrast(ix):
            wt = law[:, ix].ravel()
            return sum(s*aggregate(x[:, ix].ravel(), wt/wt.sum(), ETA)[0]
                       for s, x in ((1., net), (-1., v)))
        diffs = [contrast(mask == a) for a in np.unique(mask)]
        delete = [contrast(mask != a) for a in np.unique(mask)]
        y["win"] = sum(int(a > 1.e-12) for a in diffs)
        y["loss"] = sum(int(a < -1.e-12) for a in diffs)
        y["deletion"] = [min(delete), max(delete)]
        require(abs(contrast(mask == mask)-y["uniform"]+y["old_uniform"]) < 1.e-11, "old")
    return dict(actors=len(set(data["ids"])), subset=label, results=held)


def evaluate(root):
    archive, frozen, lock, info = [json.loads(Path(k+".json").read_bytes()) for k in
                                   ("hint-results", "noisy-freeze", "dates-data", "novel-panel")]
    require(all(digest(k) == v for k, v in frozen["sources"].items()) and
            archive["training"] == digest("hint-freeze.json"), "frozen plan")
    panels = {k: panel(root, k, archive, frozen, lock, info) for k in PANELS}
    return dict(frozen=digest("noisy-freeze.json"), parent=digest("hint-results.json"),
                evaluator=digest(__file__), panels=panels)


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("noisy-results.json"), evaluate(Path(os.environ["AV_CACHE"])))
