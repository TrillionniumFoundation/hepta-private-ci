"""Post-hoc held-group replay of the empirical upper bounds on the previous 380 examples."""
from collections import Counter,defaultdict
from fractions import Fraction
import json
from pathlib import Path
import sys

from context_score import grade
from set_value_cases import PLAN,goals,split
from set_value_math import D,MASS,Exact,exhaustive,solve
from sense_prepare import HERE,check,digest,dump,pin


def evaluate(actions,target,group):
    values = [grade(y,t) for y,t in zip(actions,target,strict=True)]
    dist = defaultdict(list)
    for g,(p,h,a,b) in zip(group,values,strict=True):
        dist[g].append(p)
    averaged = sum(Fraction(sum(x),len(x)) for x in dist.values())/(10000*len(dist))
    f1,exact,extra,miss = map(sum,zip(*values,strict=True))
    return dict(total=f1,exact=exact,extra=extra,miss=miss,macro=str(averaged),rows=pin(dump(actions)))


def decision(y,n):
    # Stable integer mass allocation by reference row, without any smoothing.
    if not y:
        return 1,1,0
    unit,extra = divmod(MASS,len(y))
    law = Counter()
    for j,z in enumerate(y):
        law[z] += unit+int(j<extra)
    choice = solve(law,n,Exact())
    check(exhaustive(law,n,choice)<MASS,"posterior")
    score = lambda z: sum(grade(z,t)[0] for t in y)
    best = max(score(z) for z in range(1<<n))
    selected = choice[0]["joint"]
    gap = best-score(selected)
    check(0<=gap and gap*MASS<len(y)*MASS+20000*extra*(len(y)-extra),"TV and rounding")
    return selected,choice[0]["majority"],gap


def fold(kind,keys,target,widths,group,bound):
    actions = defaultdict(list)
    deltas = Counter()
    references = []
    table = defaultdict(list)
    for i,key in enumerate(keys):
        table[key].append(i)
    for i,key in enumerate(keys):
        same = table[key]
        loo = [j for j in same if i!=j]
        other = [j for j in same if group[i]!=group[j]]
        check(all(widths[j]==widths[i] for j in same),"constant availability")
        references.append([i,same,loo,other])
        for mode,valid in (("fit",same),("leave_one",loo),("leave_group",other)):
            y = [target[j] for j in valid]
            a,b,gap = decision(y,widths[i])
            actions[mode].append(a)
            actions[mode+"_half"].append(b)
            deltas[mode+"_missing"] += int(not valid)
            deltas[mode+"_external_gap"] += int(gap>0)
            deltas[mode+"_support"] += len(valid)
        deltas["same_group_only"] += bool(loo and not other)
        deltas["same_group_removed"] += len(loo)-len(other)
    results = {k:evaluate(v,target,group) for k,v in actions.items()}
    check(results["fit"]["total"]<=bound["scores"] and len(table)==bound["blocks"],"upper bound")
    return dict(kind=kind,results=results,counts=deltas,rows=pin(dump(references)),
                unseen_default="first",prior_bound=bound)


def run(root,file):
    note = json.loads((HERE/"context_inputs.json").read_bytes())
    check(digest(file)==note["packet"],"X features")
    inputs = json.loads(file.read_bytes())
    raw,names,g,parts,_ = split(root)
    keys = parts["A"]
    group = [g[k] for k in keys]
    labels = goals(root,keys,raw,names)
    y = [labels[k] for k in keys]
    check(len(y)==380 and len(set(group))==83 and
          pin(dump(y))==json.loads((HERE/"context_score.json").read_bytes())["transfer"]["reference"],"targets")
    n = [sum(z>=0 for z in v) for v,_ in inputs]
    check(min(n)>0 and all(t<1<<w for t,w in zip(y,n,strict=True)),"directory")
    features = dict(count=n,votes=[tuple(v) for v,_ in inputs],
                    votes_and_neighbor=[(tuple(v),q) for v,q in inputs])
    maxima = json.loads((HERE/"context_loss.json").read_bytes())["bounds"]
    results = {kind:fold(kind,values,y,n,group,maxima[kind]) for kind,values in features.items()}
    return dict(plan=PLAN,n=len(y),groups=len(set(group)),results=results,
        code={name:digest(HERE/name) for name in ("set_value_fold.py","set_value_math.py","set_value_cases.py",
              "context_cases.py","context_loss.json","context_score.py")})


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
