"""Keep post-hoc and additional outcomes in separate files."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from chapter_replication import check,digest,HERE,save
from chapter_score import vector_id
from heads_panel import decode
from mixture_extra import FIT
from mixture_score import params,WEIGHTS,ALL
from mixture_fit import index,matrix,REFS
from heads_predict import inputs as known
from confirm_predict import inputs as additional
from confirm_panel import PLAN
from prefix_kernel import starts
from byte_prior import METHODS,evaluate


def sources(s,tag,folder):
    if tag=="existing":
        docs = folder/"d3bhprep1/groups"
        groups = known(docs)
        idx = index(folder/"d3prefix1/streams",folder/"d3mxextra1/extra")
        newdir = folder/("d3bhrun"+str(s))/"cache"
        ref = newdir/("heads_"+str(s)+".json")
        other = ["test_"+k for k in groups["languages"]]
        keys = [*ALL,*other]
    else:
        check(tag=="additional","tag")
        docs = folder/"d3btprep1/groups"
        groups = additional(docs)
        idx = {}
        newdir = folder/("d3btrun"+str(s))/"cache"
        ref = newdir/("confirm_"+str(s)+".json")
        other = keys = groups["locales"]
    info = json.loads(ref.read_bytes())
    check(info["seed"]==s and [r["key"] for r in info["rows"]]==other,"keys")
    for r in info["rows"]:
        check(r["seed"]==s and r["script"]==info["script"] and r["panel"]==info["panel"],
              "identity")
        idx[s,r["key"]] = newdir,r
    return idx,keys,groups,docs,digest(ref)


def run(s,tag,folder,out):
    start = perf_counter_ns()
    weights = folder/"d3mxfit1/mixture_fit.json"
    models = next(r["models"] for r in params(weights)["cases"] if r["seed"]==s)
    w = np.array([models[k]["w"] for k in FIT])
    idx,keys,groups,docs,receipt = sources(s,tag,folder)
    out.mkdir(mode=0o700)
    rows = []
    summed = None
    for key in keys:
        src = {k:v for k,v in groups["groups"][key].items() if k!="duplicates"}
        texts = decode(docs/(key+".bin"),src)
        p = matrix(idx,s,key)
        off,r = idx[s,key]
        with np.load(off/r["file"],allow_pickle=False) as f:
            lens = f["lens"].astype(np.int64)
        losses,q,bound = evaluate(texts,lens,p,w)
        refs = np.column_stack((p[:,3],p[:,6],p.mean(1),.5*(p[:,3]+p[:,2])))
        rcost = np.add.reduceat(-np.log(refs),starts(lens),axis=0)
        scores = np.column_stack((losses,rcost))
        per = scores.sum(0)/len(p)
        wins = [bool(x<min(per[4:])) for x in per[:4]]
        if tag=="additional":
            if summed is None:
                summed = np.zeros_like(scores)
            summed += scores
        np.save(out/(key+".npy"),scores,allow_pickle=False)
        rows.append(dict(key=key,targets=len(p),source=r["values"],per=per.tolist(),
                         wins=wins,bound=bound.tolist(),pred=vector_id(q),cases=vector_id(scores)))
        print(s,key,list(map(int,wins)),round(per[0]-min(per[4:]),6),flush=True)
    if summed is not None:
        np.save(out/"summed.npy",summed,allow_pickle=False)
    save(out/(tag+"_"+str(s)+".json"),dict(plan=PLAN,kind=tag,seed=s,methods=METHODS,refs=REFS,
         models=WEIGHTS,receipt=receipt,rows=rows,scripts={k:digest(HERE/k) for k in
         ("byte_score.py","byte_prior.py","heads_route.py","confirm_panel.py","confirm_predict.py")},
         total=vector_id(summed) if summed is not None else None,
         elapsed=perf_counter_ns()-start,production=False,settlement=False))


if __name__=="__main__":
    run(int(sys.argv[1]),sys.argv[2],*(Path(v).resolve() for v in sys.argv[3:]))
