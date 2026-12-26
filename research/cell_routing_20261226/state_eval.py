"""Fixed state comparison, preserving both improvements and failures."""
import json
from pathlib import Path
import sys

import numpy as np

from compact import batch, identity, score
from evaluate_compact import locked
from optimizers import infer
from prefix import DOMAINS,HERE, load, require
from projection_limit import ceiling, partition
from sequence import summarize
from time_state import ARMS, METHODS, digest, state

PIN = "1ddf69a9f85a87be0a7b86af353f88d51cb95a9dea2ade73b4bb50c9f876c07c"


def inputs(root,d):
    columns = locked()[d]["columns"]
    p = load(root,d,("score",))
    order = np.lexsort((np.arange(len(p.y)),p.trial,p.group,p.source))
    return batch(p,columns),p.success[order],identity(d,columns)


def evaluate(root,folder,d,register):
    data,ok,base = inputs(root,d)
    require(register["base"]==base,"profile")
    with np.load(folder/(d+".npz"),allow_pickle=False) as f:
        models = {k:f[k] for k in f.files}
    require({k:digest(v.tobytes()) for k,v in models.items()}==register["digest"],"model")
    old = json.loads((HERE/"sequence.json").read_text())[d]
    rows = {}
    for arm in ARMS:
        b = state(data,arm)
        rows[arm] = {}
        pred = {m:infer(b.x,[models[f"{arm}_{m}_{j}"] for j in range(3 if m=="full_bp" else 1)])
                for m in METHODS}
        for tag,idx in (("all",np.ones(len(b.y),bool)),("successful",ok)):
            part = b.subset(idx)
            spans = list(part.blocks())
            limits = ceiling(partition(part.x),part.y,spans)
            if arm in ("clock","both"):
                require(limits["internally_inconsistent"]==0,"clock collision")
            panel = {"limits":limits}
            for name,y in pred.items():
                summary = summarize(part.y,y[idx],spans)
                require(summary["full"]<=limits["maximum_full"] and summary["hits"]<=
                        limits["rows"]-limits["minimum_misses"],"violated empirical bound")
                if arm=="base":
                    require(summary==old["sequence"][name]["pooled"][tag] and
                            limits==old["ceilings"][tag]["compact"],"changed baseline")
                panel[name] = summary
                if tag=="all":
                    panel[name+"_task_macro"] = score(part,y[idx])
            rows[arm][tag] = panel
    return rows


def main(root,folder):
    buf = (HERE/"state_lock.json").read_bytes()
    require(digest(buf)==PIN,"lock")
    meta = json.loads(buf)
    for f,h in meta["code"].items():
        require(digest((HERE/f).read_bytes())==h,"file mismatch")
    r = {d:evaluate(root,folder,d,meta[d]) for d in DOMAINS}
    r["primary"] = {}
    for m in METHODS:
        delta = []
        for d in DOMAINS:
            x = [r[d][k]["successful"][m] for k in ("base","both")]
            delta.extend([round(x[1][f]-x[0][f],9) for f in ("full","mean_fraction")])
        r["primary"][m] = {"differences":delta,"pass":min(delta)>=0 and max(delta)>0}
    r["pin"] = PIN
    print(json.dumps(r,indent=2,sort_keys=True))


if __name__=="__main__":
    main(*(Path(a) for a in sys.argv[1:]))
