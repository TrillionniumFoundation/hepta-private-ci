"""Post hoc decomposition only. Do not change thresholds or the registered decision."""
from argparse import ArgumentParser
from collections import Counter,defaultdict
from fractions import Fraction as F
import json
from statistics import mean
from pathlib import Path
import numpy as np
from .review import ROOT,PIN,read,need,due,rebuild,PANELS


def bins():
    return defaultdict(list)


def macro(values):
    return mean(mean(v) for v in values.values())


def inspect(source,data,bound):
    cfg = read(ROOT/"freeze.json",PIN)
    result = read(data/"summary.json")
    entries = read(data/"decisions.json",result["decisions"])
    category = Counter()
    groups = defaultdict(Counter)
    macro_cells = {k:bins() for k in ("only_gated","only_compact","hits_gated","hits_compact")}
    c = F(1,5)
    j = 0
    stale = defaultdict(lambda:defaultdict(lambda:np.zeros(3)))
    for key,folder in PANELS.items():
        panel = read(source/folder/"panel.json",cfg["archives"][key]["panel"])
        if bound:
            from hashlib import sha256
            path = bound/key/"0.1B.npz"
            need(sha256(path.read_bytes()).hexdigest()==cfg["archives"][key]["archive"],"forecast file")
            with np.load(path,allow_pickle=False) as fp:
                arrays = {name:fp[name] for name in ("experts","features","weights","events")}
        start = 0
        for obj in panel:
            repo = obj["repo"]
            entry = entries[j]
            terms = Counter()
            f = np.array(obj["y"][8:])==0
            if bound:
                _,_,pred = rebuild(obj,arrays,slice(start,start+len(f)))
                start += len(f)
            a,b = [entry["warnings"][m] for m in ("gated","compact")]
            need(entry["source"]==due(obj,600),"lag")
            for i,s in enumerate(entry["source"]):
                side = "fresh" if i==s else "cold" if s<0 else "stale"
                groups[side]["n"] += 1
                groups[side]["failures"] += int(f[i])
                if s>=0 and bound:
                    for m in ("gated","compact","g6","ema"):
                        prob = 1-pred[m][s]
                        stale[(side,m)][repo] += (1.,prob,float(f[i]))
                if a[i]!=b[i]:
                    method = "gated" if a[i]=="1" else "compact"
                    terms["only_"+method] += 1
                    terms["hits_"+method] += int(f[i])
                    groups[side]["only_"+method] += 1
                    groups[side]["hits_"+method] += int(f[i])
            for field in macro_cells:
                macro_cells[field][repo].append(F(terms[field],len(f)))
            category.update(terms)
            j += 1
    need(j==len(entries),"all traces")
    x = {k:macro(v) for k,v in macro_cells.items()}
    da = x["only_gated"]-x["only_compact"]
    dt = x["hits_gated"]-x["hits_compact"]
    params = dict(counts=dict(category),by_freshness=dict(groups),
                  macro={k:float(v) for k,v in x.items()},
                  pooled_loss_delta=float(c*(category["only_gated"]-category["only_compact"])-
                                    (category["hits_gated"]-category["hits_compact"])),
                  macro_loss_delta=float(c*da-dt),
                  monotone_pause_gain=[float(-x["hits_compact"]-c*da),float(x["hits_gated"]-c*da)],
                  fixed_lists_macro_fee=float(dt/da),fixed_lists_equal_prevention=float(c*da/dt),
                  fixed_lists_pooled_fee=(category["hits_gated"]-category["hits_compact"])/
                    (category["only_gated"]-category["only_compact"]))
    if bound:
        out = {}
        for (side,m),repo_means in stale.items():
            arr = np.array(list(repo_means.values()))
            counts = arr.sum(axis=0)
            mean_risk,mean_failure = (arr[:,1:]/arr[:,:1]).mean(axis=0)
            out[side+"_"+m] = dict(repos=len(arr),macro_risk=float(mean_risk),macro_failure=float(mean_failure),
                                      pooled_risk=float(counts[1]/counts[0]),pooled_failure=float(counts[2]/counts[0]))
        params["calibration_repo_pooled_events"] = out
    return params


if __name__=="__main__":
    p = ArgumentParser()
    p.add_argument("--source",type=Path,default=ROOT.parent)
    p.add_argument("--data",type=Path,default=ROOT)
    p.add_argument("--bound",type=Path)
    print(json.dumps(inspect(**vars(p.parse_args())),sort_keys=True,indent=1,allow_nan=False))
