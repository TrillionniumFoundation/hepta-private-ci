"""Replay every message cell without re-choosing the common code on held-out data."""
import json
import os
from pathlib import Path

import numpy as np
from av_data import digest, dump
from av_opt import ETA
from clock_opt import BASE, at_clock
from dates_data import test_data
from dates_eval import PANELS, compare, measure
from dates_opt import Allocation
from hint_fit import checked
from hint_opt import bits, paired
from resource_opt import require


def combine(code, curves, reference):
    use = [next(str(m) for m in code if bits(m)[t]) for t in range(4)]
    v = np.array([curves[k]["ce"][t] for t, k in enumerate(use)])
    out = dict(stages=v.tolist(), margin=(v-reference).tolist(), floor=float(min(v-reference)),
               uniform=at_clock(v, np.full(4, .25)))
    if len(code) == 2:
        out["error"] = paired(code, curves, reference)
    return out, use


def panel(root, tag, previous, trained, inputs, info):
    subset, data, _, pred, target = test_data(root, tag, info, inputs)
    scale = np.array(json.loads(Path("av-training.json").read_bytes())["scale"])
    old = json.loads(Path("dates-freeze.json").read_bytes())
    refs, nets = {}, {}
    for k in BASE:
        p = Allocation(data, subset, "forward", "dist", k.split("_")[-1])
        key = subset+"_"+k
        x = checked(root/"dates"/(key+".npy"), old["policies"][key])
        r, y, _ = measure(p, x, pred, target, scale)
        require(abs(np.array(previous["reference"][k])-r["stages"]).max() < 1.e-11, "reference")
        refs[k] = r["stages"]
        nets[k] = y
    reference = np.max(list(refs.values()), 0)
    states, net, witness = {}, {}, {}
    problem = Allocation(data, subset, "fixed", "dist", "feedback")
    for m, saved in trained["subsets"][subset].items():
        x = checked(root/"hints"/f"{subset}_{m}.npy", saved)
        row, y, _ = measure(problem, x, pred, target, scale)
        values = np.asarray(row["stages"])
        keep = bits(int(m))
        states[m] = dict(ce=row["stages"], floor=min((values-reference)[keep]),
                         resources=row["resources"], quality_error=row["direct"],
                         rounding=row["rounding"], peak=row["peak"])
        net[m] = y
        witness[m] = dict(ce=refs[saved["witness"]])
    selected = trained["any"]["selected"]
    codes = {"-".join(map(str, r["masks"])): combine(r["masks"], states, reference)[0]
             for r in trained["codes"]}
    result, chosen = combine(selected, states, reference)
    embedded = combine(selected, witness, reference)[0]
    y = np.column_stack([net[m][:, i] for i, m in enumerate(chosen)])
    cf = np.column_stack([nets[trained["subsets"][subset][m]["witness"]][:, i]
                          for i, m in enumerate(chosen)])
    comparisons = {k: compare(y, u, data["ids"]) for k, u in {**nets, "witness": cf}.items()}
    require(abs(result["uniform"]-embedded["uniform"]-comparisons["witness"]["delta"]) < 1.e-11,
            "clock")
    return dict(calibration=subset, reference=reference.tolist(), states=states, codes=codes,
                selected=result, witness=embedded, paired=comparisons)


def evaluate(root):
    trained, scores, inputs, info = [json.loads(Path(x+".json").read_bytes()) for x in
                                      ("hint-freeze", "clock-results", "dates-data", "novel-panel")]
    require(all(digest(k) == v for k, v in trained["source"].items()) and
            scores["freeze"] == digest("clock-freeze.json"), "plan")
    groups = {k: panel(root, k, scores["panels"][k], trained, inputs, info) for k in PANELS}
    return dict(groups=groups, training=digest("hint-freeze.json"),
                parent=digest("clock-results.json"), code=digest(__file__))


if __name__ == "__main__":
    os.umask(0o077)
    result = evaluate(Path(os.environ["AV_CACHE"]))
    dump(Path("hint-results.json"), result)
    for k, r in result["groups"].items():
        print(k, r["selected"], r["witness"]["floor"])
