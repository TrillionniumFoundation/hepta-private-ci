"""Frozen candidates, historical GEPA scores and a boundary regression baseline."""
from fractions import Fraction
import json
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import sys

import numpy as np
import sklearn
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

from deferred_check import wire
from grow_search import decide
from hour_numeric import Kernel
from margin_confirm import features,grade
from margin_pairs import sample,PAIR,contrasts
from retention_search import engine,IMAGE
from routing_replay import Switch,OPTIONS,plain,check,digest,HERE

CHALLENGERS = ("M8","cache","west","left","right","switch")
ALL = CHALLENGERS+("tie_left","both","boost")
POLICY = ("guard","gepa","minimum","recent")
STAGES = range(5)
PARAMS = dict(loss="squared_error",learning_rate=0.1,max_iter=32,max_leaf_nodes=7,
              min_samples_leaf=32,l2_regularization=1.0,early_stopping=False,random_state=0)


def watch():
    return perf_counter_ns(),process_time_ns()


def elapsed(start):
    return [b-a for a,b in zip(start,watch())]


def score(s,g,f):
    def single(i):
        return int(sum(a*b for a,b in zip(s,OPTIONS[i],strict=True))>g)
    result = [0,single(75631),single(60792),single(112281),single(99404),
              f(s,g),int(plain(s,1)>g),single(94203)]
    check(result[5]==result[3+int(s[0]>=0)])
    return result


def develop(root,api,f):
    data,rows = sample(root,api)
    ref = json.loads((HERE/"margin_pack.json").read_bytes())
    check(rows==ref["rows"] and digest(data)==ref["input"] and sklearn.__version__=="1.8.0")
    pairs = iter(PAIR.iter_unpack(data))
    train = {}
    xx,yy = [],[]
    for city,key,n,hit,loss,reads,stamp in rows:
        records = [next(pairs) for _ in range(n)]
        if city:
            continue
        items = [[hit,loss,reads] for _ in CHALLENGERS]
        for row in records:
            s,g,save,increase = row[:6],row[6],row[7],row[8]
            xx.append([*s,g])
            yy.append(save)
            for k,v in enumerate(score(s,g,f)[:len(items)]):
                items[k][0] += increase*v
                items[k][1] -= save*v
        check(key not in train)
        train[key] = items
    check(next(pairs,None) is None and len(train)==46)
    model = HistGradientBoostingRegressor(**PARAMS).fit(xx,yy)
    return train,model,dict(examples=len(xx),design=digest(wire([xx,yy])),train=digest(wire(train)),
                            params=PARAMS,version=sklearn.__version__,gepa=IMAGE)


def choose(lib,a,b,seed):
    check(set(a).isdisjoint(b) and a and b)
    table = dict(a,**b)
    check(all(len(v)==6 for v in table.values()))
    t = watch()
    result,cost = decide(lib,table,sorted(a),sorted(b),seed)
    accepted = result["accepted"]
    def key(k):
        def metric(part):
            total = sum(r[0][1] for r in part.values())
            loss = sum(r[k][1] for r in part.values())
            hits = sum(r[k][0]-r[0][0] for r in part.values())
            return Fraction(total-loss,max(1,total)),hits
        (early,h1),(late,h2) = metric(a),metric(b)
        return min(early,late),min(h1,h2),early+late,late,h2
    least = max((k for k in accepted if key(k)[1]>=0),key=lambda k:key(k)[:3])
    newest = max((k for k in accepted if key(k)[4]>=0),key=lambda k:key(k)[3:])
    pick = [result["H"],result["E"],least,newest]
    check(len(pick)==len(POLICY) and all(k in accepted for k in pick))
    cost["all"] = elapsed(t)
    stamp = digest(wire(result.pop("sequence")))
    return dict(trace=stamp,choices=dict(zip(POLICY,pick)),log=result,
                train=len(a),validation=len(b),seed=seed,inputs=digest(wire([a,b]))),cost


def meta(traces):
    # A proposal can change only after at least one realized comparison.
    current = "guard" if not traces else traces[-1]["active"]
    gain = {k:[Fraction(),0,0,0] for k in POLICY}
    for block in traces[-2:]:
        arch = block["choice"]["choices"]
        rows = block["table"]
        for rule in POLICY:
            for r in rows.values():
                a,b = r[arch[current]],r[arch[rule]]
                gain[rule][0] += Fraction(a[1]-b[1],max(1,r[0][1]))
                gain[rule][1] += b[0]-a[0]
                gain[rule][2] += a[1]-b[1]
                gain[rule][3] += int(a[1]>b[1])-int(a[1]<b[1])
    valid = [k for k,(frac,hits,value,wins) in gain.items()
             if frac>0 and hits>=0 and value>0 and wins>0]
    selected = max(valid,key=gain.get) if valid else current
    review = {k:[str(v[0]),*v[1:]] for k,v in gain.items()}
    return current,selected,review


def phase(index,lib,old,prior):
    check(index in STAGES and len(prior)==index and [v["index"] for v in prior]==list(range(index)))
    early = {k:v for k,v in old.items() if int(k[-4:])<=2021}
    late = {k:v for k,v in old.items() if int(k[-4:])>2021}
    chain = [early,late]+[{str(b["index"])+"-"+k:r[:6] for k,r in b["table"].items()} for b in prior]
    decision,charge = choose(lib,*chain[-2:],20260+index)
    start = watch()
    parent,active,review = meta(prior)
    charge["meta"] = elapsed(start)
    return dict(index=index,choice=decision,parent=parent,active=active,review=review,
                previous=[digest(wire(b)) for b in prior]),charge


def actions(visible,api,f,model):
    base,steps,_ = features(visible,api)
    check((base,steps)==contrasts(visible,api))
    if len(steps)<10:
        return None
    inputs = [[*s,min(g,3048)] for i,j,s,g in steps]
    out = model.predict(inputs)
    bits = [score(s,g,f)+[int(round(float(z)*10**6)>0)]
            for (i,j,s,g),z in zip(steps,out,strict=True)]
    masks = []
    for column in zip(*bits,strict=True):
        mask = base.copy()
        for move,(i,j,_,_) in zip(column,steps,strict=True):
            if move:
                mask.remove(j)
                mask.add(i)
        check(len(mask)==len(base))
        masks.append(sorted(mask))
    check(len(masks)==len(ALL) and len(base)==len(set(base)))
    return masks


def lock(root,hour,native,gepa):
    lib = engine(gepa)
    f = Switch(native)
    api = Kernel(hour)
    try:
        old,model,stamp = develop(root,api,f)
        first,clock = phase(0,lib,old,[])
        # Exercise the next two updates on deterministic synthetic table outcomes.
        history = []
        for i in range(3):
            tmp,cost = phase(i,lib,old,history)
            table = {str(j):[[24+(k%3),100+(7*j+11*k+19*i)%27,6] for k in range(len(ALL))]
                     for j in range(8)}
            history.append(dict(**tmp,table=table))
        check(history[0]["choice"]==first["choice"])
        return dict(development=stamp,initial=first,synthetic=digest(wire(history)),
                    models=ALL,selectors=POLICY)
    finally:
        api.close()
        f.close()


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(lock(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
