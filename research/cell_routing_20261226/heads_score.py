"""Public aggregate only. Reconstruct exactly the two previous test groups."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from chapter_replication import check,save,HERE,digest
from chapter_score import vector_id
from heads_panel import PLAN,decode
from heads_predict import PANEL,inputs
from mixture_extra import FIT
from mixture_fit import index,matrix,REFS,references
from mixture_score import ALL,params,select,WEIGHTS
from heads_route import METHODS,route

PREVIOUS = "d5bbc361c0050a318e79314172b5866b832ff8b640655ffdffc30917344ba908"


def score(seed,groups,old,more,new,weights,prior,out):
    start = perf_counter_ns()
    info = inputs(groups)
    idx = index(old,more)
    labels = ["test_"+k for k in info["languages"]]
    manifest = new/("heads_"+str(seed)+".json")
    receipt = json.loads(manifest.read_bytes())
    check(receipt["panel"]==PANEL and receipt["script"]==digest(HERE/"heads_predict.py")
          and receipt["seed"]==seed and [r["key"] for r in receipt["rows"]]==labels,"extension")
    for r in receipt["rows"]:
        check(r["seed"]==seed and r["panel"]==PANEL and r["script"]==receipt["script"] and
              (seed,r["key"]) not in idx,"overlap")
        idx[seed,r["key"]] = new,r
    check(digest(prior)==PREVIOUS,"reference")
    seen = {r["key"]:r for r in json.loads(prior.read_bytes())["rows"] if r["seed"]==seed}
    models = next(r["models"] for r in params(weights)["cases"] if r["seed"]==seed)
    bank = np.array([models[k]["w"] for k in FIT])
    out.mkdir(mode=0o700)
    cases = []
    for k in (*ALL,*labels):
        docs = decode(groups/(k+".bin"),info["groups"][k])
        p = matrix(idx,seed,k)
        lens = np.asarray([len(t)-1 for t in docs])
        check(len(p)==int(sum(lens)),"shape")
        source = idx[seed,k][1]
        with np.load(idx[seed,k][0]/source["file"],allow_pickle=False) as f:
            check(np.array_equal(f["lens"],lens),"lengths")
        # Main predictions use no label. Metadata lookup is confined to the
        # competing header control after scoring.
        losses,ns,pid,seq = route(p,lens,docs,bank)
        refs = references(p)
        header = select(k) if k in ALL else "max"
        controls = [-np.log(p@np.array(models[name]["w"])).mean() for name in ("max",header)]
        if k in seen:
            check(np.max(np.abs(refs-np.array(seen[k]["ref"])))<1.e-10 and
                  np.max(np.abs(np.array(controls)-np.array(seen[k]["loss"])[[0,2]]))<1.e-10,
                  "prior")
        check(len(seq)==len(docs) and seq.shape[1]==len(METHODS),"sequences")
        np.save(out/(k+".npy"),seq,allow_pickle=False)
        wins = [bool(v[0]<refs.min()) for v in losses]
        cases.append(dict(key=k,targets=len(p),sequences=len(docs),ref=refs.tolist(),
                          controls=controls,losses=losses,wins=wins,ns=ns,source=source["values"],
                          prediction=pid,sequence=vector_id(seq)))
        print(k,[int(v) for v in wins],round(losses[0][0]-refs.min(),5),flush=True)
    save(out/("route_"+str(seed)+".json"),dict(seed=seed,plan=PLAN,weights=WEIGHTS,panel=PANEL,
         extension=digest(manifest),ref=PREVIOUS,methods=METHODS,refs=REFS,rows=cases,
         scripts={k:digest(HERE/k) for k in ("heads_score.py","heads_route.py","heads_predict.py",
                                            "heads_panel.py")},elapsed_ns=perf_counter_ns()-start,
         settlement=False,production=False))


if __name__=="__main__":
    score(int(sys.argv[1]),*(Path(p).resolve() for p in sys.argv[2:]))
