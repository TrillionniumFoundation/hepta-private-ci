"""Exhaust the rational action changes of a fixed vector-valued household model."""
from collections import Counter,defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import combinations,product
import json
import os
from pathlib import Path
import sys

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor

from price_memory import first,second,segment
from quarter_bare import mapped
from weekly_verify import choose,cost,fingerprint,prices,read_json,require

LOCK = "6fedc9ef1be7a7c8eb11606162e114bc0c7f7d993baf287652c6b5d638772643"
CAPS = (28000000,2000000,56000000,4000000,1,27)
BAD = 2**64-1


def oracle(a,b,m,n,t,j):
    if m+n==0 or any(v>u for v,u in zip((a,b,m,n,t,j),CAPS,strict=True)):
        return BAD
    return ((a*n+b*m)*2+t)*32+j


def validate(fn):
    count = 0
    for args in product(*[sorted(set([0,1,cap-1,cap,cap+1,BAD])) for cap in CAPS]):
        require(fn(*args)==oracle(*args),"key domain")
        count += 1
    return count


def candidates(lines):
    cuts = {Fraction(0)}
    for (a,b),(c,d) in combinations(lines,2):
        if b!=d and (c-a)*(b-d)>=0:
            cuts.add(Fraction(c-a,b-d))
    values = sorted(cuts)
    for i,r in enumerate(values):
        m,n = r.numerator,r.denominator
        yield (m,n,0),m,n
        if i+1==len(values):
            yield (m,n,1),m+n,n
        else:
            upper = values[i+1]
            yield (m,n,1),m+upper.numerator,n+upper.denominator


def ordering(fn,lines,parent,m,n):
    keys = [fn(a,b,m,n,t,27-j) for j,((a,b),t) in enumerate(zip(lines,parent,strict=True))]
    require(max(keys)<BAD and len(set(keys))==28,"key")
    indices = set(sorted(range(28),key=keys.__getitem__,reverse=True)[:sum(parent)])
    result = [int(j in indices) for j in range(28)]
    require(result==choose([a*n+b*m for a,b in lines],parent),"order")
    return result


def sample(lines,task,fn,counts,changes,tape,totals):
    x,y,p,parent = task
    fixed = sum(parent) in (0,28)
    counts["fixed" if fixed else "active"] += 1
    def pick(m,n):
        if fixed:
            return parent
        counts["keys"] += 28
        return ordering(fn,lines,parent,m,n)
    def grade(bits):
        return np.asarray(cost(x,y,p,bits),dtype=np.int64)
    for name,m,n in (("zero",0,1),("one",1,1),("hits",1,0)):
        bits = pick(m,n)
        totals[name] += grade(bits)
        tape.update(bytes(bits))
    if fixed:
        return
    previous = None
    for event,m,n in candidates(lines):
        bits = pick(m,n)
        counts["probes"] += 1
        if bits!=previous:
            tape.update(np.asarray(event,dtype="<i8").tobytes()+bytes(bits))
            if previous is not None:
                delta = grade(bits)-grade(previous)
                changes[event] += delta
                counts["switch"] += 1
            previous = bits


def model(ad,bd,at,bt,cd,g):
    train = np.vstack((ad["M"],bd["M"]))
    values = np.vstack((at,bt))
    z = 28*values[:,0]
    h = 30*values[:,1]-z
    rounded = np.rint(h)
    require(np.max(np.abs(h-rounded))<1e-12 and set(rounded)<=set([0,2]),"targets")
    forest = ExtraTreesRegressor(n_estimators=48,max_features=0.75,min_samples_leaf=12,
                                 random_state=32150+g,n_jobs=1)
    forest.fit(train,np.column_stack((z,rounded)))
    tape = sha256()
    prediction = np.zeros((len(cd["M"]),2))
    for tree in forest.estimators_:
        prediction += tree.predict(cd["M"])
        state = tree.tree_
        for array in (state.children_left,state.children_right,state.feature,state.threshold,state.value):
            tape.update(np.asarray(array).tobytes())
    compressed = np.rint(prediction*(1000000/48)).astype("<i8")
    require(np.all(compressed>=0) and np.all(compressed<=CAPS[:2]),"range")
    return compressed.reshape(-1,28,2),tape.hexdigest()


def group(a,b,c,terms,g,fn):
    ad,at = segment(a,terms,g,4,True)
    bd,bt = segment(b,terms,g,3,True)
    cd,requests = segment(c,terms,g,5,False)
    values,artifact = model(ad,bd,at,bt,cd,g)
    tape = sha256(values.tobytes())
    totals = {k:np.zeros(2,dtype=np.int64) for k in ("zero","one","hits")}
    changes = defaultdict(lambda:np.zeros(2,dtype=np.int64))
    counts = Counter()
    for lines,task in zip(values.tolist(),requests,strict=True):
        sample(lines,task,fn,counts,changes,tape,totals)
    order = sorted(changes,key=lambda e:(Fraction(e[0],e[1]),e[2]))
    events = [[*e,*changes[e].tolist()] for e in order]
    return dict(events=events,counts=counts,totals={k:v.tolist() for k,v in totals.items()},
                reads=sum(sum(v[-1]) for v in requests),trace=tape.hexdigest(),model=artifact)


def study(parts,label,w,native):
    require(label in ("retention","coverage") and w in range(3),"scope")
    parse = first if label=="retention" else second
    a,b,c = [parse(parts,w,k,n) for k,n in [("A",140),("B",112),("C",168)]]
    terms = prices(a)
    prior = read_json(f"{label}_results{w}.json")["groups"]
    handles = []
    try:
        fn = mapped(native,LOCK,"price_dual",handles)["dual_key"]
        domain = validate(fn)
        groups = [group(a,b,c,terms,g,fn) for g in range(10)]
        require(all(q["reads"]==r["G"]["reads"] for q,r in zip(groups,prior,strict=True)),"quota")
        return dict(kernel=LOCK,code=fingerprint(Path(__file__)),label=label,wave=w,groups=groups,domain=domain)
    finally:
        while handles:
            os.close(handles.pop())


if __name__=="__main__":
    source,label,w,kernel = sys.argv[1:]
    print(json.dumps(study(Path(source),label,int(w),Path(kernel)),sort_keys=True,separators=(",",":")))
