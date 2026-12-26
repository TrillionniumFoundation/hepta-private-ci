"""Exact rational one-decision audit. Public simulations, no network or release API."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
import teachers as t
from teachers import require

LEVELS = (F(1),F(3,2),F(2),F(3),F(9),F(27))
PAIRS = (("own","all"),("own","three"),("three","roles"))
UNITS = ("component","episode")


def sign(x):
    return 1 if x>0 else -1 if x<0 else 0


def central(m,ratio):
    require(type(m) is int and isinstance(ratio,F) and ratio>=1,"central law")
    h,odd = divmod(abs(m),2)
    wrong = 1/((ratio+1 if odd else 2)*ratio**h)
    return 1-wrong if m>0 else wrong


def response(v,ratio):
    require(type(v) is int and v in (-1,0,1) and isinstance(ratio,F) and ratio>=1,"local law")
    return (ratio if v==1 else 1)/(ratio+1) if v else F(1,2)


def majority(counts,ratio):
    require(isinstance(ratio,F) and ratio>=1 and type(counts) is tuple and len(counts)==3 and all(type(n) is int and 0<=n<=1024 for n in counts),"slots")
    # Multiply probability generating functions, keeping a common denominator.
    weights = [1]
    denominator = 1
    for v,n in zip((-1,0,1),counts):
        p = response(v,ratio)
        a,b = p.numerator,p.denominator
        for _ in range(n):
            weights.append(0)
            for i in range(len(weights)-1,0,-1):
                weights[i] = (b-a)*weights[i]+a*weights[i-1]
            weights[0] *= b-a
            denominator *= b
    n = sum(counts)
    require(len(weights)==n+1 and sum(weights)==denominator,"convolution")
    return F(2*sum(weights[n//2+1:])+(weights[n//2] if n%2==0 else 0),2*denominator)


def policies(counts):
    margin = counts[2]-counts[0]
    yield "clear",F(1+sign(margin),2)
    for ratio in LEVELS:
        yield "central/"+str(ratio),central(margin,ratio)
        yield "local/"+str(ratio),majority(counts,ratio)


def models(study,target):
    stock = {name:t.block(study.collect(name,0,True),study.actions) for name in t.NAMES}
    other = t.combine(stock,[name for name in t.NAMES if name!=target],study.actions)
    heads = {"own":t.train(stock[target]),"all":t.train(t.combine(stock,t.NAMES,study.actions)),
             "three":t.train(other),"roles":t.train(other,True)}
    names = {k:sha256(np.asarray(v,dtype="<i8").tobytes()).hexdigest() for k,v in heads.items()}
    return heads,names


def ballot_groups(folder,study,target):
    _,eps = t.load(folder,study.domain,target)
    groups = []
    samples = set()
    for ep in eps:
        if t.prefix.task_root(study.domain,ep["task_id"]) in study.blocks[1]:
            members = [row.sample for row in t.prefix.project(study.domain,target,ep)]
            require(not samples.intersection(members),"overlap")
            groups.append(members)
            samples.update(members)
    require(samples=={s.sample for s in study.collect(target,1)},"episode coverage")
    return groups


def votes(study,rows,groups,a,b):
    by_sample = {s.sample:int(y==s.y)-int(x==s.y) for s,x,y in zip(rows,a,b,strict=True)}
    ep = [sign(sum(by_sample[ticket] for ticket in slot)) for slot in groups]
    left,right = (t.metric(study,rows,p) for p in (a,b))
    require(set(left)==set(right)=={study.cluster[k] for k in study.blocks[1]},"components")
    cl = [sign(right[j]-left[j]) for j in left]
    return {unit:tuple(v.count(s) for s in (-1,0,1)) for unit,v in zip(UNITS,(cl,ep))}


def measures(study,rows,pred):
    y = np.array([s.y for s in rows])
    return dict(hits=int((y==pred).sum()),false_tool=int(((y==0)&(pred!=0)).sum()),
                balanced=t.mean(t.metric(study,rows,pred)),
                tools=t.mean(t.metric(study,rows,pred,tools=True)))


def fold(folder,study,target):
    heads,weights = models(study,target)
    rows = study.collect(target,1)
    groups = ballot_groups(folder,study,target)
    pred = {k:t.predict(rows,h)[0] for k,h in heads.items()}
    setting = {}
    for a,b in PAIRS:
        counts = votes(study,rows,groups,pred[a],pred[b])
        setting[a+"-"+b] = {u:dict(counts=list(v),select={k:str(p) for k,p in policies(v)})
                            for u,v in counts.items()}
    # No scoring row or outcome passed to a vote.
    trial = study.collect(target,2)
    quality = {k:measures(study,trial,t.predict(trial,h)[0]) for k,h in heads.items()}
    return dict(domain=study.domain,target=target,positions=len(trial),
                choices=setting,quality=quality,weights=weights)


def summarize(folds):
    out = {}
    for a,b in PAIRS:
        pair = a+"-"+b
        for unit in UNITS:
            result = defaultdict(Counter)
            for row in folds:
                x,y = (row["quality"][k] for k in (a,b))
                sel = row["choices"][pair][unit]["select"]
                diff = y["balanced"]-x["balanced"]
                for name,p in [("baseline",F(0)),("proposal",F(1)),
                               ("oracle",F(1+sign(diff),2)),*((k,F(v)) for k,v in sel.items())]:
                    wrong = p if diff<0 else 1-p if diff>0 else F(0)
                    record = result[name]
                    record["choose"] += p
                    record["wrong"] += wrong
                    record["regret"] += abs(diff)*wrong/len(folds)
                    for k in x:
                        v = x[k]+p*(y[k]-x[k])
                        record[k] += v if k in ("hits","false_tool") else v/len(folds)
            out[pair+"/"+unit] = {k:{m:str(val) for m,val in r.items()} for k,r in result.items()}
    return out


def run(folder):
    folds = []
    for domain in t.prefix.DOMAINS:
        study = t.prepare(folder,domain)
        for target in t.NAMES:
            folds.append(fold(folder,study,target))
    require(sum(v["positions"] for v in folds)==3914,"coverage")
    summary = summarize(folds)
    for row in folds:
        for stats in row["quality"].values():
            for k in ("tools","balanced"):
                stats[k] = str(stats[k])
    return dict(folds=folds,summary=summary,public_simulation=True,release=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
