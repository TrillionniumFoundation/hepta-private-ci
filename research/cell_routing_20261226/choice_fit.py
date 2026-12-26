"""Select against logged-history dev targets and freeze all method comparisons."""
import json
from pathlib import Path
import sys

import numpy as np

from choice_model import MIX,ITERS,contrast,fit,newton,certify
from lexical_fit import clock
from method_data import sha
from method_eval import PINS,reopen
from method_fit import LOCK
from method_model import RIDGES,PENALTY,as_design,sufficient,assess
from method_stage import load,sources
from prefix import HERE,require

CODES = (*LOCK,"choice_fit.py","choice_model.py","method_eval.py","CHOICE_PLAN.md")
ARMS = ("pair","mix","blind_pair","blind_mix","newton","terminal")


def solve(root,folder,work,out,reverse):
    tr,dv = [load(root,folder,s) for s in ("train","dev")]
    old = reopen(work)
    previous = json.loads((HERE/"method_fit1.json").read_text())
    t = clock()
    raw,trial = as_design(tr),as_design(dv)
    times = dict(assemble=(clock()-t).tolist())
    n,m,d = raw.shape
    t = clock()
    g,b = sufficient(raw,tr.label)
    times["sufficient"] = (clock()-t).tolist()
    require([sha(g),sha(b)]==previous["stats"],"old moments")
    t = clock()
    extra = contrast(raw,tr.label)
    times["extra"] = (clock()-t).tolist()
    logs = {}
    selected = {}
    def one_round():
        for ablate in ((True,False) if reverse else (False,True)):
            prefix = "blind_" if ablate else ""
            oldname = "no_action" if ablate else "direct"
            history,weights = [],[]
            elapsed = []
            for gamma in MIX:
                for penalty in RIDGES:
                    t = clock()
                    w = fit(g,b,extra,m,gamma,penalty,ablate)
                    stage = clock()
                    metrics = assess(trial,dv.label,[w])
                    stop = clock()
                    if not gamma:
                        ref = dict(previous["methods"][oldname]["history"][RIDGES.index(penalty)])
                        require(ref.pop("step")==penalty and ref==metrics,"base compatibility")
                    elapsed.append([(stage-t).tolist(),(stop-stage).tolist()])
                    history.append(dict(gamma=gamma,penalty=penalty,**metrics))
                    weights.append(w)
            logs[prefix+"grid"] = history
            times[prefix+"grid"] = elapsed
            for arm,indices in (("pair",range(len(history)-len(RIDGES),len(history))),
                                ("mix",range(len(history)))):
                j = max(indices,key=lambda idx:history[idx]["correct"])
                selected[prefix+arm] = history[j],weights[j]
    def iterate():
        t = clock()
        first = m*fit(g,b,extra,m,0,m*n*PENALTY)
        times["first_check"] = (clock()-t).tolist()
        history = []
        times["iterations"] = []
        best = -1
        before = clock()
        for w,r,stop in newton(raw,tr.label,first):
            stage = clock()
            if r["step"] in ITERS or stop:
                metrics = assess(trial,dv.label,[w])
                r.update(metrics)
                if metrics["correct"]>best:
                    selected["newton"] = r,w.copy()
                    best = metrics["correct"]
                if stop:
                    selected["terminal"] = r,w.copy()
            history.append(r)
            t = clock()
            times["iterations"].append([(stage-before).tolist(),(t-stage).tolist()])
            before = t
        logs["iterations"] = history
        t = clock()
        logs["adam"] = certify(raw,tr.label,old["softmax"][0],n*PENALTY)
        times["adam_check"] = (clock()-t).tolist()
    for step in ((iterate,one_round) if reverse else (one_round,iterate)):
        step()
    require(set(selected)==set(ARMS),"selected")
    np.savez(out,**{k:t[1] for k,t in selected.items()})
    return dict(source=sources(CODES),fits=PINS,extra=sha(extra),log=logs,
                chosen={k:t[0] for k,t in selected.items()},ns=times)


if __name__=="__main__":
    print(json.dumps(solve(*(Path(k) for k in sys.argv[1:5]),bool(int(sys.argv[5]))),
                     indent=2,sort_keys=True))
