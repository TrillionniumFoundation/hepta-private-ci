"""Retrospective comparison on the ten published cohorts. No unseen period is read."""
from collections import Counter,defaultdict
from datetime import date,timedelta
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import numpy as np

from meter_source import check,sample
from quarter_bare import mapped
from weekly_data import build,features,windows
from weekly_forest import train,predict
from weekly_swap import LOCK,UNIT,select

DENOM = (32,16,8,4,2,1)


def score(x,y,p,chosen):
    error = [abs(a-b) for a,b in zip(x,y,strict=True)]
    hits = sum(bool(k)==(d>p) for d,k in zip(error,chosen,strict=True))
    total = sum(p if k else d for d,k in zip(error,chosen,strict=True))
    return total*UNIT//(28*p+sum(error)),hits


def run(folder,native,g):
    first = date(2012,1,1)+timedelta(days=105*g)
    blocks = [sample(folder,g,q) for q in ("A","B")]
    x,y,models = build(blocks,first)
    test = sample(folder,g,"C")
    public = []
    problems = []
    for col,rows in test.items():
        p = models[col]["p"]
        h = models[col]["shared"]["cut"]
        prior = None
        for values,labels in windows(rows,first+timedelta(days=70)):
            public.append(features(values,prior,p,first.weekday()))
            parent = [int(v>h) for v in values]
            problems.append((values,labels,p,parent))
            prior = values
    inputs = np.vstack(public)
    outputs = {k:predict(k,reg,inputs).reshape(-1,28,2)
               for k,reg in train(x,y,32150+g)}
    owned = []
    totals = defaultdict(Counter)
    calls = 0
    tape = sha256()
    try:
        fn = mapped(native,LOCK,"weekly",owned)["weekly_key"]
        for i,(old,true,p,base) in enumerate(problems):
            c0,h0 = score(old,true,p,base)
            q = sum(base)
            totals["parent"].update(loss=c0,hits=h0,reads=q)
            top = sorted(range(28),key=lambda j:abs(true[j]-old[j]),reverse=True)[:q]
            cost,hits = score(old,true,p,[int(j in top) for j in range(28)])
            totals["oracle"].update(loss=cost,hits=hits,reads=q)
            errors = np.abs(np.array(old)-true)
            frac = errors/(28*p+sum(errors))
            truth = (frac-frac.mean()+1)/2
            for name,v in outputs.items():
                means = v[i,:,0].tolist()
                for den in (0,*DENOM) if name=="contrast" else (0,):
                    arm = name if den==0 else name+"_"+str(den)
                    radii = ((v[i,:,1]+den-1)//den).tolist() if den else [0]*28
                    picks,guard = select(fn,means,radii,base)
                    calls += 28
                    check(sum(picks)==q,"budget")
                    new,right = score(old,true,p,picks)
                    swap = sum(k>l for k,l in zip(picks,base))
                    totals[arm].update(loss=new,hits=right,reads=q,swaps=swap,
                                       moved=int(swap>0),better=int(new<c0),worse=int(new>c0))
                    if name=="contrast" and swap:
                        covered = all(abs(UNIT*v0-mean)<=r for v0,mean,r in
                                      zip(truth,means,radii,strict=True))
                        totals[arm].update(covered=int(covered),met=int(c0-new>=2*guard))
                        check(not covered or c0-new>=2*guard,"conditional guarantee")
                    tape.update(bytes(picks))
    finally:
        while owned:
            os.close(owned.pop())
    return dict(group=g,totals=totals,calls=calls,actions=tape.hexdigest())


def main(folder,native,start,end):
    check(0<=start<end<=10,"range")
    results = [run(folder,native,g) for g in range(start,end)]
    summary = defaultdict(Counter)
    for r in results:
        for arm,k in r["totals"].items():
            summary[arm].update(k)
    return dict(groups=results,totals=summary,calls=sum(r["calls"] for r in results))


if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4])),
                     sort_keys=True,indent=2))
