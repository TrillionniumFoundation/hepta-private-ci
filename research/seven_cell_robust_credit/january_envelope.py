"""Post-hoc feasibility for January. Keep the registered trial separate."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

import numpy as np

from january_margin import SITES,ARMS,one
from margin_cpu import OPTIONS
from margin_pairs import contrasts
from hour_numeric import Kernel
from mix_margin_cpu import panels,digest,HERE
from scale_audit import check

CONTROLS = ("M8","both","east","cache")
Q = (60889,79796)


def rebuild(path,hour):
    book = json.loads((HERE/"january_margin.json").read_bytes())
    check(book["sites"]==14 and book["hours"]==6073 and book["passes"] is False)
    machine = Kernel(hour)
    options = np.asarray(OPTIONS,dtype=np.int32)
    results,control = [],[]
    try:
        for site in sorted(SITES):
            entry = book["entries"][site]
            check((path/(site+".csv")).is_file())
            _,(stamp,rows) = one((path,site))
            check(stamp==entry["raw"])
            if entry["days"]<10:
                continue
            mask,steps = contrasts([[s,x] for s,x,y in rows],machine)
            truth = [abs(x-y) for _,x,y in rows]
            raw = entry["scores"]
            check([sum((v>20)==(i in mask) for i,v in enumerate(truth)),
                   sum(20 if i in mask else v for i,v in enumerate(truth)),len(mask)]==
                  [x//2 for x in raw["M8"]])
            features = np.asarray([v for _,_,v,_ in steps],dtype=np.int32)
            threshold = np.asarray([t for _,_,_,t in steps],dtype=np.int32)
            change = np.asarray([[truth[i]-truth[j],2*(int(truth[i]>20)-int(truth[j]>20))]
                                 for i,j,_,_ in steps],dtype=np.int64)
            delta = (options@features.T>threshold)@change
            def expected(name):
                return [(raw["M8"][1]-raw[name][1])//2,(raw[name][0]-raw["M8"][0])//2]
            for k,i in ARMS.items():
                check(delta[i].tolist()==expected(k))
            results.append(delta)
            control.append([expected(k) for k in CONTROLS])
    finally:
        machine.close()
    check(len(results)==book["used"]==13)
    return np.stack(results,axis=1),np.asarray(control,dtype=np.int64).transpose(1,0,2)


def accepts(x,y):
    # x: rule, site, metric. y: baseline, site, metric.
    delta = x[:,None]-y[None]
    net = delta.sum(2)
    wins = (delta[:,:,:,0]>0).sum(2)
    return (net[:,:,0]>0)&(net[:,:,1]>=0)&(wins>=9)


def interval(a,b,pa,pb,controls,prior=True):
    # p selects b. Each comparison amounts to the sign of a linear interpolation.
    rules = []
    if prior:
        rules += [(int(x),int(y),i%2==0) for i,(x,y) in enumerate(zip(pa,pb,strict=True))]
    votes = []
    for v in controls:
        left,right = a-v,b-v
        rules.extend((int(x),int(y),i==0) for i,(x,y) in enumerate(zip(left.sum(0),right.sum(0),strict=True)))
        votes.append([(int(x),int(y)) for x,y in zip(left[:,0],right[:,0],strict=True)])
    grid = {F(0),F(1)}
    for x,y,strict in rules+[(x,y,True) for group in votes for x,y in group]:
        if x*y<0:
            grid.add(F(x,x-y))
    line = sorted(grid)
    probes = line+[(u+v)/2 for u,v in zip(line,line[1:])]
    def good(p):
        r,s = p.denominator-p.numerator,p.numerator
        return all(r*x+s*y>=int(strict) for x,y,strict in rules) and all(
            sum(r*x+s*y>0 for x,y in group)>=9 for group in votes)
    return next((str(p) for p in sorted(probes) if good(p)),None),len(probes)


def evaluate(root,hour,table):
    data,control = rebuild(root,hour)
    old = panels(table)
    prior = json.loads((HERE/"mix_margin_direct.json").read_bytes())
    pairs = prior["win_pairs"]
    check(list(Q) in pairs and len(pairs)==97)
    check(np.abs(data).max()<2**30)
    fixed = np.stack([data[i]+data[j] for i,j in pairs])
    passed = accepts(fixed,2*control)
    singles = accepts(data,control)
    labels = {False:"january_only",True:"joint"}
    cases = {}
    for mode,name in labels.items():
        solutions = []
        tested = 0
        for i,j in pairs:
            p,n = interval(data[i],data[j],old[:,i],old[:,j],control,mode)
            tested += n
            if p is not None:
                solutions.append([i,j,p])
        cases[name] = dict(cells=tested,count=len(solutions),first=solutions[:5])
    cold = data[list(Q)]
    shared = control[CONTROLS.index("cache")]
    loss = (cold-shared).sum(1)[:,0]
    check(max(loss)<0)
    def record(eligible):
        ids = np.where(eligible.all(1))[0]
        return dict(total=len(eligible),by_control=eligible.sum(0).tolist(),all=len(ids),
                    first=int(ids[0]) if len(ids) else None)
    return dict(controls=CONTROLS,cache_delta=loss.tolist(),current=record(singles),equal=record(passed),
                varied=cases,one_hot=prior["history"]["single"]["prefixes"][-1]["options"],
                digest=digest(data.astype("<i8").tobytes()),new_worlds=0,registered=False)


if __name__=="__main__":
    print(json.dumps(evaluate(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
