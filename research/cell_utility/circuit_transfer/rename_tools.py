"""Public single-step classification with an immutable local call indicator."""
from collections import Counter,defaultdict
from fractions import Fraction as F
import json
from pathlib import Path
import sys

import numpy as np
import ballot as b
from ballot import t,require

MODES = ("before","free","gate","rank","agree","conditional")
HARD = ("rank","agree","conditional")
BALANCED = ("balanced","tools")
RATIO = F(3)


def names(rows,heads):
    # The diagnostic computes all rows, separate from conditional service cost.
    design = np.asarray([(*s.x,1) for s in rows],np.int64)
    w = np.asarray(heads,np.int64)
    require(w.shape[:2]==(2,65) and w.shape[2]>=2 and
            max(int(w.max()),-int(w.min()))<=8*t.prefix.Q,"head range")
    out = np.empty(len(rows),np.int64)
    for role in range(2):
        mask = design[:,0]==role
        out[mask] = (design[mask]@w[role,:,1:]).argmax(1)+1
    return out


def combine(base,prop,rank0,rank1,expert):
    require(all(np.all(a>=1) for a in (rank0,rank1,expert)) and
            np.array_equal(base,np.where(base>0,rank0,0)) and
            np.array_equal(prop,np.where(prop>0,rank1,0)),"factorization")
    values = dict(before=base,free=prop,gate=np.where(prop>0,rank0,0),
                  rank=np.where(base>0,rank1,0),agree=np.where((base>0)&(prop>0),prop,base),
                  conditional=np.where(base>0,expert,0))
    require(all(np.array_equal(values[k]>0,base>0) for k in HARD),"gate moved")
    return values


def tool_only(study,target,scope):
    sources = [n for n in t.NAMES if n!=target or scope=="all"]
    steps = [s for name in sources for s in study.collect(name,0,True) if s.y>0]
    require(all(any(s.x[0]==r for s in steps) for r in range(2)),"empty role")
    return t.train(t.block(steps,study.actions),True)


def upper(rows,base):
    # Same fixed base and identical public features require a common nonzero choice.
    counts = defaultdict(Counter)
    for step,pred in zip(rows,base,strict=True):
        if pred and step.y:
            counts[step.x][step.y] += 1
    return dict(fixed_reply=sum(int(p==0 and r.y==0) for p,r in zip(base,rows,strict=True)),
                free_names=sum(sum(c.values()) for c in counts.values()),
                equal_features=sum(max(c.values()) for c in counts.values()),
                conflicting=sum(len(c)>1 for c in counts.values()))


def score(study,rows,base,pred):
    result = b.measures(study,rows,pred)
    y = np.asarray([s.y for s in rows])
    result.update(corrected=int(((base!=y)&(pred==y)).sum()),
                  lost=int(((base==y)&(pred!=y)).sum()),
                  switched=int((pred!=base).sum()),
                  renamed=int(((pred!=base)&(base>0)&(pred>0)).sum()),
                  flipped=int(((pred>0)!=(base>0)).sum()),
                  missed=int(((pred==0)&(y>0)).sum()),
                  misnamed=int(((pred!=base)&(pred>0)&(y>0)&(pred!=y)).sum()),
                  wrong_tool=int(((pred!=y)&(pred>0)&(y>0)).sum()))
    require(result["hits"]+result["missed"]+result["false_tool"]+
            result["wrong_tool"]==len(y),"exhaustiveness")
    return result


def error_range(counts):
    n = sum(counts)
    options = [b.majority(counts,RATIO)]
    for slot,f in enumerate(counts):
        if not f:
            continue
        keep = tuple(k-int(i==slot) for i,k in enumerate(counts))
        # Direct finite sum over honest counts, with a fixed additional report.
        size = [F(1)]
        for i,v in enumerate(keep):
            p = (F(1,4),F(1,2),F(3,4))[i]
            for _ in range(v):
                size = [(1-p)*x+p*y for x,y in zip(size+[0],[0]+size)]
        require(sum(size)==1 and len(size)==n,"probability")
        for reported in range(2):
            options.append(sum(x*F(1+b.sign(2*(j+reported)-n),2) for j,x in enumerate(size)))
    return options[0],min(options),max(options)


def fold(folder,study,target):
    models,_ = b.models(study,target)
    groups = b.ballot_groups(folder,study,target)
    data = {}
    banks = {key:tool_only(study,target,key) for key in ("all","three")}
    for a,z in b.PAIRS:
        def all_preds(rows):
            left,right = models[a],models[z]
            third = banks["all" if z=="all" else "three"]
            return combine(t.predict(rows,left)[0],t.predict(rows,right)[0],
                           names(rows,left),names(rows,right),names(rows,third))
        train = study.collect(target,1)
        aux = all_preds(train)
        laws = {}
        for mode in HARD:
            counts = b.votes(study,train,groups,aux["before"],aux[mode])["component"]
            mid,low,high = error_range(counts)
            laws[mode] = dict(counts=list(counts),p=mid,low=low,high=high)
        test = study.collect(target,2)
        values = all_preds(test)
        base = values["before"]
        scores = {key:score(study,test,base,pred) for key,pred in values.items()}
        ceiling = upper(test,base)
        for mode in HARD:
            require(scores[mode]["hits"]<=ceiling["fixed_reply"]+ceiling["equal_features"],"ceiling")
            require(all(scores[mode][k]==scores["before"][k] for k in ("false_tool","missed")),
                    "changed indicator")
        effect = {k:scores["free"][k]-scores["gate"][k]-scores["rank"][k]+scores["before"][k]
                  for k in ("hits","balanced","tools")}
        data[a+"-"+z] = dict(calls=int((base>0).sum()),ceiling=ceiling,rows=len(test),
                             quality=scores,votes=laws,interaction=effect)
    return dict(domain=study.domain,target=target,pairs=data)


def aggregate(rows):
    ref = [r["quality"]["before"] for r in rows]
    totals = defaultdict(Counter)
    votes = defaultdict(Counter)
    costs = Counter()
    costs["positions"] = sum(row["rows"] for row in rows)
    costs["extra_max"] = sum(row["calls"] for row in rows)
    for row,old in zip(rows,ref,strict=True):
        costs.update(row["ceiling"])
        costs["interaction"] += row["interaction"]["hits"]
        for mode,stats in row["quality"].items():
            for k,x in stats.items():
                totals[mode][k] += x/len(rows) if k in BALANCED else x
            if mode not in HARD:
                continue
            law = row["votes"][mode]
            p,low,high = (law[x] for x in ("p","low","high"))
            acc = votes[mode]
            acc["extra"] += p*row["calls"]
            for k in ("hits","corrected","lost","false_tool","missed","switched","wrong_tool",*BALANCED):
                gap = stats[k]-old[k]
                v = old[k]+gap*p
                acc[k] += v/len(rows) if k in BALANCED else v
                if k in BALANCED:
                    acc[k+"_min"] += (old[k]+min(gap*low,gap*high))/len(rows)
                    acc[k+"_wins"] += int(gap>0)
    baseline = totals["before"]
    for mode in HARD:
        v = votes[mode]
        v["pass"] = all(v[k]>baseline[k] and v[k+"_min"]>=baseline[k] for k in BALANCED)
    return dict(cost=costs,all=totals,private=votes)


def clean(v):
    if isinstance(v,dict):
        return {key:clean(s) for key,s in v.items()}
    if isinstance(v,list):
        return [clean(x) for x in v]
    return str(v) if isinstance(v,F) else v


def run(folder):
    folds = []
    for domain in t.prefix.DOMAINS:
        study = t.prepare(folder,domain)
        for target in t.NAMES:
            folds.append(fold(folder,study,target))
    summary = {key:aggregate([f["pairs"][key] for f in folds]) for key in folds[0]["pairs"]}
    return clean(dict(folds=folds,summary=summary,production=False))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),separators=(",",":"),sort_keys=True))
