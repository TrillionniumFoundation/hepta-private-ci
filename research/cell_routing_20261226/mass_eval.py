"""Compare error types and decision timing under frozen training mass choices."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

import numpy as np
from threadpoolctl import threadpool_info

from compact import batch, score
from construct_eval import check as check_prior
from construct_fit import collect, digest, prepare
from mass import RATIOS, baseline, encode, panel
from optimizers import infer
from prefix import DOMAINS, HERE, TEACHERS, load, require

PIN = "251777c24e791ef2452cc47692c602beeb3e5e5a7634b1d912e647044b769e67"


def clocking(root,d,cfg,previous):
    cols,data,dev,prior = prepare(root,d)
    require(cols==cfg["columns"],"encoding")
    ref = baseline(previous)
    arms = previous["arms"]["full_bp"]
    times = []
    orders = list(RATIOS)
    for j in range(-1,5):
        current = {}
        methods = ("bp","panel") if j % 2 else ("panel","bp")
        for name in methods:
            if name == "bp":
                best,_,snap,_,wall = collect("full_bp",data,dev,prior)
                require(best == arms["selected"] and all(
                    digest(p)==arms["digest"][str(k)] for k,p in snap.items()), "reference")
                current["bp"] = wall
                del snap
            else:
                order = orders[j%4:]+orders[:j%4]
                metrics,weights,pred,k,wall,amount = panel(data,dev,prior,ref,order)
                require(encode(k) == cfg["choice"] and all(digest(p)==cfg["digest"][encode(key)]
                        for key,p in weights.items()), "weighted replay")
                current.update(panel=wall,**amount)
                del metrics, weights, pred
        if j>=0:
            times.append(current)
    centers = {k:median(row[k] for row in times) for k in times[0]}
    return dict(samples=times, median=centers)


def detail(test,p,ref):
    result = dict(scores=score(test,p), paired={})
    for j,name in enumerate(TEACHERS):
        choose = test.teacher == j
        gold,seq,prior,task = [a[choose] for a in (test.y,p,ref,test.group)]
        u = seq==gold
        v = prior==gold
        types = dict(extra=(seq>0)&(gold==0),miss=(seq==0)&(gold>0),
                     other=(seq>0)&(gold>0)&(seq!=gold),hit=u)
        counts = {k:int(x.sum()) for k,x in types.items()}
        require(sum(counts.values()) == len(seq), "errors")
        delta = []
        for g in np.unique(task):
            m = task==g
            delta.append(F(int(u[m].sum())-int(v[m].sum()),int(m.sum())))
        result["paired"][name] = dict(counts,task_delta=[str(x) for x in delta],
                         mean=str(sum(delta)/len(delta)), wins=sum(x>0 for x in delta),
                         losses=sum(x<0 for x in delta), changed=int((seq!=prior).sum()))
    return result


def predict(root,folder,original,d,cfg,previous):
    test = batch(load(root,d,("score",)),cfg["columns"])
    with np.load(original/(d+".npz"),allow_pickle=False) as z:
        stored = previous["arms"]["full_bp"]
        k = stored["selected"]
        params = [z[f"full_bp_{k}_{j}"] for j in range(3)]
        require(digest(params)==stored["digest"][str(k)],"BP model")
        ref = infer(test.x,params)
    record = {"bp":detail(test,ref,ref)}
    with np.load(folder/(d+".npz"),allow_pickle=False) as z:
        for name,tag in dict(cfg["selected"],panel=cfg["choice"]).items():
            keys = cfg["digest"][tag]
            weights = [z[f"{tag}_{j}"] for j in range(len(keys))]
            require(digest(weights)==keys, "candidate")
            record[name] = detail(test,infer(test.x,weights),ref)
    for row in record.values():
        row["quality"] = all(row["scores"][k]+.005 >= record["bp"]["scores"][k]
                             for k in ("old","new","o4"))
    return record


def main(root,folder,original):
    raw = (HERE/"mass_lock.json").read_bytes()
    require(sha256(raw).hexdigest()==PIN,"decision")
    doc = json.loads(raw)
    for k,h in doc["source"].items():
        require(sha256((HERE/k).read_bytes()).hexdigest()==h,"dependency")
    prev = check_prior()
    pools = threadpool_info()
    require(pools and all(y["num_threads"]==1 for y in pools),"BLAS")
    out = dict(pin=PIN, code=sha256(Path(__file__).read_bytes()).hexdigest())
    for d in DOMAINS:
        records = predict(root,folder,original,d,doc[d],prev[d])
        costs = clocking(root,d,doc[d],prev[d])
        ok = records["panel"]["quality"] and costs["median"]["panel"] < costs["median"]["bp"]
        out[d] = dict(metrics=records,ns=costs,passed=ok)
    out["both"] = all(out[d]["passed"] for d in DOMAINS)
    print(json.dumps(out,sort_keys=True,separators=(",",":")))


if __name__ == "__main__":
    main(*(Path(v) for v in sys.argv[1:]))
