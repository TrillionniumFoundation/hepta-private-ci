"""Use development request matches, no test data. Keep private fitting arrays out of source control."""
import json
from pathlib import Path
import sys

import numpy as np

from argument_model import ARMS,fit_order,assess,eligible
from argument_stage import LOCK,load
from lexical_fit import clock
from method_data import sha
from method_stage import sources
from prefix import require

FILES = (*LOCK,"argument_model.py","method_model.py","argument_fit.py")


def run(folder,out,reverse):
    train,dev = [load(folder,k) for k in ("train","dev")]
    stage = json.loads((folder/"stage.json").read_text())
    doc = dict(stage=stage,code=sources(FILES),models={},ns={})
    doc["ns"]["stage"] = stage.pop("ns")
    ix = eligible(train)
    doc["train"] = dict(eligible=len(ix),pairs=int((np.diff(train.bound)[ix]-1).sum()),
                        supported=int((train.target>=0).sum()),all=len(train.target))
    pkg = {}
    for name in reversed(ARMS) if reverse else ARMS:
        t = clock()
        times = []
        best,history = None,[]
        for k,p in fit_order(train,name):
            t1 = clock()
            r = dict(point=k,**assess(dev,p),weights=[sha(q) for q in p])
            history.append(r)
            key = lambda a:(a["objects"],a["correct"])
            if best is None or key(r)>key(best):
                best = r
                for j,w in enumerate(p):
                    pkg[f"{name}{j}"] = w.copy()
            t2 = clock()
            times.append(dict(fit=(t1-t).tolist(),dev=(t2-t1).tolist()))
            t = t2
        doc["models"][name] = dict(selected=best,history=history)
        doc["ns"][name] = times
        print(name,best["point"],best["objects"],best["correct"],sum(v["fit"][0] for v in times)/1e9,flush=True)
    np.savez(out.with_suffix(".npz"),**pkg)
    out.with_suffix(".json").write_text(json.dumps(doc,sort_keys=True,indent=2)+"\n")


def recover(path):
    doc = json.loads(path.with_suffix(".json").read_text())
    require(doc["code"]==sources(FILES),"fit inputs")
    with np.load(path.with_suffix(".npz"),allow_pickle=False) as bundle:
        out = {}
        for name in ARMS:
            scores = doc["models"][name]
            best = scores["selected"]
            require(best==max(scores["history"],key=lambda v:(v["objects"],v["correct"])),"selection")
            p = [bundle[f"{name}{j}"] for j in range(len(best["weights"]))]
            require([sha(w) for w in p]==best["weights"],"model")
            out[name] = p
    return out


if __name__=="__main__":
    run(Path(sys.argv[1]),Path(sys.argv[2]),bool(int(sys.argv[3])))
