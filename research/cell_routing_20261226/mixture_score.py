"""Reload frozen weights. Use an explicit domain header only in control #2."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from chapter_replication import check,save,digest,SEEDS,HERE
from chapter_score import vector_id
from prefix_experiment import TEST
from mixture_extra import PLAN,FIT,UNSEEN
from mixture_fit import REFS,index,matrix,references

WEIGHTS = "158f00249df40e3365ee3beabec41f86e185cd15096943917d756618aaf7238d"
FROZEN = "f21eb57517dc93d76c2ee6df435bef0394522c48"
PRIMARY = ("reset",*TEST)
ALL = (*FIT,*PRIMARY,"carry",*UNSEEN)
METHODS = ("max","mean","header")


def select(k):
    if k in FIT:
        return k
    if k in ("reset","carry"):
        return FIT[0]
    if k in TEST:
        return k.removeprefix("test_")
    check(k in UNSEEN,"domain")
    return "max"


def params(path):
    check(digest(path)==WEIGHTS,"fit")
    data = json.loads(path.read_bytes())
    check(data["plan"]==PLAN and data["refs"]==list(REFS) and
          [x["seed"] for x in data["cases"]]==list(SEEDS),"version")
    for k,h in data["scripts"].items():
        check(digest(HERE/k)==h,"script")
    return data


def run(base,extra,fit,out):
    fixed = params(fit)
    start = perf_counter_ns()
    idx = index(base,extra)
    rows = []
    for c in fixed["cases"]:
        s = c["seed"]
        for k in ALL:
            p = matrix(idx,s,k)
            key = select(k)
            w = np.stack([c["models"][name]["w"] for name in ("max","mean",key)])
            check(np.all(w>=0) and np.all(np.abs(w.sum(1)-1)<1.e-12),"simplex")
            ref = references(p)
            q = p@w.T
            check(np.all((q>0)&(q<=1+2.e-15)),"probabilities")
            scores = -np.log(q).mean(axis=0)
            if key=="max":
                check(np.array_equal(q[:,0],q[:,2]),"undeclared")
            if k in FIT:
                j = FIT.index(k)
                check(np.allclose(c["reference"][j],ref,rtol=0,atol=1.e-12) and
                      c["inputs"][j]==vector_id(p),"repeat fitting group")
            results = scores<ref.min()
            rows.append(dict(seed=s,key=k,header=key,targets=len(p),ref=ref.tolist(),
                        loss=scores.tolist(),all=results.tolist(),
                        inputs=vector_id(p),predictions=vector_id(q)))
            print(s,k,[int(v) for v in results],flush=True)
    save(out,dict(plan=PLAN,freeze=FROZEN,weights=WEIGHTS,script=digest(Path(__file__)),
                  refs=REFS,methods=METHODS,rows=rows,elapsed_ns=perf_counter_ns()-start,
                  live=False,production=False,settlement=False))


if __name__=="__main__":
    run(*(Path(p).resolve() for p in sys.argv[1:]))
