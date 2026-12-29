"""Paired deletion diagnostics. Preserve alignment across locales and seeds."""
import json
from pathlib import Path
import sys

import numpy as np

from chapter_replication import check,digest,save,SEEDS
from chapter_score import vector_id
from byte_score import sources


def metrics(x,n):
    check(x.shape==(len(n),8) and len(n)>1 and np.all(n>0) and
          np.isfinite(x).all() and np.all(x>=0),"cases")
    total = x.sum(axis=0)
    per = total/n.sum()
    loo = (total-x)/(n.sum()-n[:,None])
    # Re-select the best of four references after each deletion.
    gap = loo[:,4:].min(axis=1)-loo[:,0]
    u = loo[:,2]-loo[:,0]
    j = 4+int(per[4:].argmin())
    a = x[:,j]-x[:,0]
    return [len(n),int(n.sum()),j-4,float(per[j]-per[0]),float(gap.min()),
            float(gap.max()),float(per[2]-per[0]),float(u.min()),float(u.max()),
            int((a>0).sum()),int((a==0).sum()),int((a<0).sum())]


def run(root,dst):
    aligned = []
    parts = []
    common = None
    for seed in SEEDS:
        for tag in ("existing","additional"):
            idx,keys,groups,docs,prior = sources(seed,tag,root)
            base = root/("d3bt"+tag+str(seed))/"results"
            file = base/(tag+"_"+str(seed)+".json")
            run = json.loads(file.read_bytes())
            check(run["receipt"]==prior and run["kind"]==tag and run["seed"]==seed,"score")
            results = {}
            if tag=="additional":
                summed = np.zeros((2048,8))
                targets = np.zeros(2048,dtype=np.int64)
            for key,row in zip(keys,run["rows"],strict=True):
                x = np.load(base/(key+".npy"),allow_pickle=False)
                d,r = idx[seed,key]
                with np.load(d/r["file"],allow_pickle=False) as f:
                    n = f["lens"].astype(np.int64)
                check(key==row["key"] and vector_id(x)==row["cases"] and
                      r["values"]==row["source"] and n.sum()==row["targets"] and
                      np.max(np.abs(x.sum(axis=0)/n.sum()-row["per"]))<1.e-11,"vectors")
                results[key] = metrics(x,n)
                if tag=="additional":
                    check(len(n)==2048,"alignment")
                    summed += x
                    targets += n
            unit = dict(tag=tag,seed=seed,file=digest(file),cells=results)
            if tag=="additional":
                saved = np.load(base/"summed.npy",allow_pickle=False)
                check(np.array_equal(summed,saved) and vector_id(summed)==run["total"],"aligned")
                if common is None:
                    common = targets
                check(np.array_equal(common,targets),"targets")
                unit["aggregate"] = metrics(summed,targets)
                if seed!=2931:
                    aligned.append(summed)
            parts.append(unit)
    check(len(aligned)==3,"seeds")
    save(dst,dict(units=parts,joint=metrics(np.sum(aligned,axis=0),3*common),
         columns=["n","targets","reference","gain","low","high","gain_u","low_u","high_u",
                  "won","tied","lost"],source=digest(Path(__file__)),production=False,settlement=False))


if __name__=="__main__":
    run(*(Path(p).resolve() for p in sys.argv[1:]))
