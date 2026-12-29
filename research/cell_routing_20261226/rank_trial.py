"""Matched 64-dimensional readouts. Keep per-image losses on the host."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

import torch

from image_trial import setup,ORDERS,REPLAY,draws,digest,require,arrayid,save,HERE
from image_pairs import summary
from temporal_state import extract,mse
from rank_readout import fit_rank,predict,vectors

PLAN = "48c546834b1ec4276096be962e3cb53463e1eb2b"
TEMP = "dce1837d5269258a1c566b994e6f699e82e2b293b40c87d277f99722864b84d6"
PAIR = "3220fcb6bd59dd33c499064f8075028b46aa5a89a53b31dc30bf2c5920a851fd"


def errors(path,pin):
    x = torch.load(path,map_location="cpu",weights_only=True)
    require(pin==arrayid(x),"errors")
    return x


def one(s,old,r,orig,prior,train,types,data,out):
    torch.manual_seed(s)
    model = train.make_model("hcsn_state",types)
    model.eval()
    model.requires_grad_(False)
    t0 = clock()
    i,stream = draws(s)
    require(old["training_index"]==stream==r["training_index"] and s==r["seed"]==old["seed"],"stream")
    u,ids = i.flatten().unique(return_inverse=True)
    require(torch.equal(u[ids],i.flatten()) and len(u)==old["distinct"],"indices")
    images = data["train"][0][u]
    valid = data["validation"][0]
    t1 = clock()
    z,_ = extract(model,images)
    zv,_ = extract(model,valid)
    t2 = clock()
    rows,fits = {},{}
    for arm in ("last","four","all"):
        fits[arm],rows[arm] = fit_rank(arm,z,images,ids,zv,valid)
        print(s,arm,rows[arm]["winner"],rows[arm]["fit_ns"],flush=True)
    del z,zv
    test = data["test"][0]
    t3 = clock()
    zq,_ = extract(model,test)
    t4 = clock()
    diff = {}
    case = {}
    for k,fit in fits.items():
        t = clock()
        pred = predict(fit,vectors(zq,k))
        ns = clock()-t
        case[k] = (pred-test.double()).square().reshape(-1,4,7,28).mean((2,3))
        rows[k].update(mse(pred,test),predict_ns=ns,code=[arrayid(a) for a in fit],
                       prediction=arrayid(pred),errors=arrayid(case[k]))
    torch.save(case,out/("rank_"+str(s)+".pt"))
    last = case["last"]
    for k in ("four","all"):
        diff[k+"_tail_gain"] = last[:,-1]-case[k][:,-1]
    ref = torch.load(prior/("errors_"+str(s)+".pt"),weights_only=True,map_location="cpu")
    for k in rows:
        require(arrayid(ref[k])==r["profiles"][k]["error"],"past errors")
        diff[k+"_gain"] = (ref[k]-case[k]).mean(1)
    for k in ("E","G"):
        h = next(v["errors"] for v in old["rows"] if v["key"]==k)
        e = errors(orig/("img"+str(s))/k/"residuals.pt",h)
        diff["all_over_"+k] = e-case["all"].mean(1)
    return dict(seed=s,index=stream,distinct=len(u),index_ns=t1-t0,extract_ns=t2-t1,
                observe_ns=t4-t3,arms=rows,paired={k:summary(d.numpy()) for k,d in diff.items()}),diff


def run(src,subset,replay,orig,pairs,prior,out):
    train,types,data = setup(src,subset,replay)
    prev = prior/"temporal.json"
    require(digest(prev)==TEMP and digest(pairs)==PAIR,"prior")
    out.mkdir(mode=0o700)
    files = json.loads(pairs.read_bytes())["files"]
    history = json.loads(prev.read_bytes())
    rows,values = [],[]
    for s,r in zip(ORDERS,history["rows"],strict=True):
        old = orig/("image_"+str(s)+".json")
        require(digest(old)==files[old.name],"prior run")
        row,diff = one(s,json.loads(old.read_bytes()),r,orig,prior,train,types,data,out)
        rows.append(row)
        if s!=2953:
            values.append(diff)
    joint = {k:summary(torch.stack([v[k] for v in values]).mean(0).numpy()) for k in values[0]}
    save(out/"rank.json",dict(plan=PLAN,replay=REPLAY,temporal=TEMP,pairs=PAIR,rows=rows,
         joint=joint,sources={k:digest(HERE/k) for k in ("image_readout.py","temporal_state.py",
              "image_trial.py","image_pairs.py","rank_readout.py","rank_trial.py")},
         settlement=False,production=False))


if __name__=="__main__":
    run(*(Path(p).resolve() for p in sys.argv[1:]))
