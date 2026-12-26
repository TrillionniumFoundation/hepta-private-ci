"""Development-only fit and deterministic selection. No test tape is loaded."""
import json
from pathlib import Path
import sys

import numpy as np

from lexical_fit import clock
from method_model import DIRECT,MODELS,RIDGES,as_design,sufficient,ridge,lexical,steps,assess
from method_stage import load,sources,CODE
from method_data import sha
from prefix import require

LOCK = (*CODE,"method_fit.py","method_model.py","lexical_fit.py","prefix.py")


def fit(root,folder,out,reverse):
    tr,dv = [load(root,folder,s) for s in ("train","dev")]
    verification = json.loads((folder/"features.json").read_text())
    ns = dict(stage=verification.pop("ns"))
    t = clock()
    raw,trial = as_design(tr),as_design(dv)
    ns["join"] = (clock()-t).tolist()
    report = dict(features=verification,ns=ns,methods={},source=sources(LOCK))
    t = clock()
    g,b = sufficient(raw,tr.label)
    ns["sufficient"] = (clock()-t).tolist()
    report["stats"] = [sha(g),sha(b)]
    params = {}
    for name in MODELS[::-1] if reverse else MODELS:
        t = clock()
        if name in DIRECT:
            iterator = ((a,ridge(g,b,raw.shape[1],a,name)) for a in RIDGES)
        elif name=="lexical":
            iterator = iter([(0,lexical())])
        else:
            iterator = steps(raw,tr.label,name)
        history = []
        stats = np.zeros((2,2),np.int64)
        best = -1
        for step,p in iterator:
            now = clock()
            stats[0] += now-t
            item = dict(step=step,**assess(trial,dv.label,p))
            history.append(item)
            if item["correct"]>best:
                best = item["correct"]
                selected = item
                picked = [q.copy() for q in p]
            t = clock()
            stats[1] += t-now
        ns[name] = dict(train=stats[0].tolist(),development=stats[1].tolist())
        report["methods"][name] = dict(history=history,selected=selected,
                                       parameters=sum(a.size for a in picked))
        for j,a in enumerate(picked):
            params[f"{name}_{j}"] = a
    require(set(report["methods"])==set(MODELS),"arms")
    np.savez(out,**params)
    return report


if __name__=="__main__":
    print(json.dumps(fit(*(Path(p) for p in sys.argv[1:4]),bool(int(sys.argv[4]))),
                     indent=2,sort_keys=True))
