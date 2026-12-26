"""Reprice all feasible candidates, then lock what will actually be evaluated."""
import json
import os
from pathlib import Path
import numpy as np
from av_data import digest, dump
from bank_data import read
from bank_opt import deliver
from reserve_fit import bindings
from reserve_opt import Reserve, tasks
from reserve_polish import polish
from resource_opt import require


def lock(root):
    parent = json.loads(Path("bank-freeze.json").read_bytes())
    folder = root/"retention"
    rows = {}
    for key, spec in tasks():
        initial = json.loads((folder/(key+".json")).read_bytes())
        require(tuple(initial.pop("spec")) == spec and initial.pop("sources") == bindings()
                and initial["table"] == digest(folder/(key+".npy")), "original identity")
        subset, anchor, mode, kind = spec
        d = read(root, "cal", subset)
        p = Reserve(d, *spec)
        before = np.load(folder/(key+".npy"), allow_pickle=False)
        best, stats = polish(p, before, initial)
        path = folder/(key+"-final.npy")
        np.save(path, best, allow_pickle=False)
        v, _, _, _, _, score, cost = p.value(best)
        y, loss, paid, _ = deliver(d["prior"], d["y"], d["offers"], p.increments(best), d["scale"])
        gap = max(abs(y-score).max(), abs(paid-cost).max())
        require(gap < 1.e-10 and abs(v-stats["value"]) < 1.e-10 and p.violation(best) < 1.e-10,
                "decoding")
        if kind != "floor":
            prior = parent["models"][f"{subset}_{kind}_{mode}_RLH"]
            require(prior["value"] <= stats["upper"]+1.e-10, "bank inclusion")
        require(stats["upper"] >= initial["hold"]-1.e-10, "neural inclusion")
        ce, _ = p.individual(y)
        stats.update(table=digest(path), initial=initial, fixed=p.events.value(y, "fixed")[0],
                     forward=p.events.value(y, "forward")[0], floor=float(min(ce-p.base)),
                     retention=(d["w"] @ best[p.cut:][p.nodes]).tolist(),
                     loss=(d["w"] @ loss.mean(1)).tolist(), use=(d["w"] @ paid).tolist(), error=gap)
        rows[key] = stats
        print(key, "%.8f" % v, "%.3g" % stats["gap"], flush=True)
    for key, (subset, anchor, mode, kind) in tasks():
        if mode == "feedback":
            other = key.replace("feedback", "single")
            require(rows[key]["upper"]+1.e-10 >= rows[other]["value"], "information")
    return dict(models=rows, inputs={**bindings(), **{k: digest(k) for k in (
        "reserve_freeze.py", "reserve_price.py", "reserve_polish.py")}})


if __name__ == "__main__":
    os.umask(0o077)
    result = lock(Path(os.environ["AV_CACHE"]))
    dump(Path("reserve-freeze.json"), result)
    print(max(r["gap"] for r in result["models"].values()))
