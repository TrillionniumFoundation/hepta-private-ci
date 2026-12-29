"""Compare the archived fast model to previously saved dense arrays and decisions."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from .archive import load
from .engine import FAMILIES,PINS,RESEARCH,digest,linear,need
from .prove import BASE,DEST,ONLINE,TOL,choice,err,inputs
from .run import route


def ordered(engine,x):
    hs = []
    saved = {k:[] for k in FAMILIES}
    for start in range(0,len(x),2):
        h,y,_ = engine.forward(x[start:start+2])
        hs.append(h)
        for k in saved:
            saved[k].append(y[k])
    return np.concatenate(hs),{k:np.concatenate(v) for k,v in saved.items()}


def metrics(x,m,old,new,streams):
    errors = {k:err(old[k],new[k]) for k in FAMILIES}
    need(max(errors.values())<TOL,"head trajectory changed")
    a,b = choice(x,old),choice(x,new)
    scores = []
    for i,p in enumerate(streams):
        truth = np.array(list(p["y"]),int)[8:]
        z = slice(7,7+len(truth))
        scores.extend(zip(truth,old["PRED"][i,z,i%4],new["PRED"][i,z,i%4]))
    y,f,g = np.array(scores,float).T
    return dict(profile=m.identity,comparisons=int(a.size),
                all_decision_changes=int((a!=b).sum()),head_errors=errors,
                streams=len(streams),valid_targets=len(y),
                threshold_changes=int(np.sum((f>=.5)!=(g>=.5))),
                reference_brier=float(np.mean((np.clip(f,0,1)-y)**2)),
                structured_brier=float(np.mean((np.clip(g,0,1)-y)**2)))


def original(a,size):
    model = load(a.archive,size,False)
    streams = json.loads((BASE/"panel.json").read_bytes())
    f = a.bundle/"corrected"/size/"predictions.npz"
    p = json.loads((BASE/"prediction_check.json").read_bytes())["models"][size]
    need(sha256(f.read_bytes()).hexdigest()==p["predictions_sha256"],"baseline replay")
    with np.load(f,allow_pickle=False) as z:
        x = z["x"]
        prior = {k:z[k] for k in FAMILIES}
    _,new = ordered(model,x)
    ans = metrics(x,model,prior,new,streams)
    ans["synthetic_positions"] = int(len(x[len(streams):])*x.shape[1])
    return ans


def online(a,size):
    model = load(a.archive,size)
    raw = (ONLINE/"panel.json").read_bytes()
    p = json.loads((ONLINE/(size+".json")).read_bytes())
    need(sha256(raw).hexdigest()==p["panel"] and model.parent==p["parent"]
         and PINS[size]["manifest"]==p["pin"],"online identity")
    streams = json.loads(raw)
    x = inputs(streams)
    with np.load(a.replays/(size+".npz"),allow_pickle=False) as z:
        h = z["h"]
        saved = z["base"]
        need(digest(h)==p["outputs"]["h"] and digest(saved)==p["outputs"]["base"],"online hidden")
    prior = {k:linear(h,*model.readouts[k]) for k in FAMILIES}
    need(err(prior["PRED"],saved)<TOL,"readout")
    prior["PRED"] = saved
    g,new = ordered(model,x)
    ans = metrics(x,model,prior,new,streams)
    ans["valid_events"] = sum(len(v["y"]) for v in streams)
    ans["hidden"] = err(h,g)
    need(ans["hidden"]<TOL,"online state mismatch")
    return ans


def english(a,size):
    saved = json.loads((RESEARCH/"hcsn_semantic_20261228/results.json").read_bytes())
    source = a.requests.read_bytes()
    need(sha256(source).hexdigest()==saved["data"]["outputs_sha256"]["requests.json"],"request identity")
    requests = json.loads(source)
    actual = route(load(a.archive,size),a.drive/size/"body.json",requests)
    check = json.loads((RESEARCH/"hcsn_internal_edit_20261228/diagnostic.json").read_bytes())[size]["local"]
    profile = digest(np.asarray(actual["choices"],dtype="i1"))
    need(profile==check["decision_sha256"] and actual["patterns"]==check["patterns"],"changed decision")
    return dict(requests=len(requests),patterns=actual["patterns"],identical=True,decision_sha256=profile)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("archive","bundle","drive","replays","requests"):
        p.add_argument(key,type=Path)
    p.add_argument("--output",type=Path)
    a = p.parse_args()
    for size in PINS:
        data = dict(size=size, baseline=original(a,size), installed=online(a,size),english=english(a,size))
        if a.output:
            a.output.mkdir(parents=True,exist_ok=True)
            with (a.output/(size+".json")).open("x") as f:
                f.write(json.dumps(data,indent=2,allow_nan=False)+"\n")
        else:
            need(data==json.loads((DEST/"panels"/(size+".json")).read_bytes()),"panel report differs")
        print(size,data["baseline"]["all_decision_changes"],data["installed"]["all_decision_changes"],
              data["english"],flush=True)
