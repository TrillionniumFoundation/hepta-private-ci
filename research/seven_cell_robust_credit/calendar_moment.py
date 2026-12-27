"""Household calendar moments. Only summaries of previous training inputs enter a new segment."""
from hashlib import sha256
from itertools import product
import json
from math import sqrt
import os
from pathlib import Path
import struct
import sys

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor

from coverage_check import raw_table as coverage
from quarter_bare import mapped
from retention_check import columns,raw_table as retention
from week_share import evaluate
from weekly_frozen import encode
from weekly_swap import LOCK
from weekly_verify import base_bits,fingerprint,prices,read_json,require

NATIVE = "135d0274788ca1a76075fcb129d65540e0893e3ea88cab56757e63396850dc06"
MAX = 10**6
BAD = 2**64-1
ARMS = ("S1x10","R0","R3","R7","offset","static","mean")
CHANGED = [16,17,18,19,20,31,32,33,34]
DAY = [tuple(j for j in range(28) if j%4==i%4 and (j//4 in (2,3))==(i//4 in (2,3)))
       for i in range(28)]


def expected(x,n,s,q):
    if (x<=MAX and 1<=n<=64 and s<=n*MAX and q<=s*MAX and n*q>=s*s):
        return q+n*x*x-2*x*s
    return BAD


def limits(native):
    trace = sha256()
    tests = good = 0
    for problem in product((0,1,MAX-1,MAX,MAX+1,BAD),(0,1,2,63,64,65,BAD),
                           (0,1,MAX,64*MAX,64*MAX+1,BAD),(0,1,MAX,MAX**2,64*MAX**2,64*MAX**2+1,BAD)):
        v = native(*problem)
        require(v==expected(*problem),"domain")
        tests += 1
        good += v!=BAD
        trace.update(v.to_bytes(8,"little"))
    for n in range(1,65):
        samples = [(i*i*911+n*13)%(MAX+1) for i in range(n)]
        for x in (0,MAX,n*37):
            w = native(x,n,sum(samples),sum(v*v for v in samples))
            require(w==sum((x-v)**2 for v in samples),"reconstruction")
            trace.update(w.to_bytes(8,"little"))
            tests += 1
            good += 1
    return dict(tests=tests,valid=good,trace=trace.hexdigest())


def summary(seq):
    require(len(seq)%28==0 and all(type(v)==int and 0<=v<=MAX for v in seq),"observed values")
    return [(len(seq)//28,sum(seq[i::28]),sum(x*x for x in seq[i::28])) for i in range(28)]


def pack(moment):
    return b"".join(struct.pack("<QQQ",*row) for row in moment)


def values(v,n,s,q,p,native):
    err = native(v,n,s,q)
    require(err!=BAD and n*err==(n*v-s)**2+n*q-s*s,"native moment")
    return [s/(n*p),sqrt(n*q-s*s)/(n*p),abs(n*v-s)/(n*p),sqrt(err/n)/p]


def design(x,history,p,frozen,offset,static,base,native):
    now = summary(x)
    past = summary([] if static else history)
    joined = []
    for i,(n,s,q) in enumerate(past):
        j = 4*(i//4)+(i+offset)%4
        a,b,c = frozen[j]
        joined.append((n+a,s+b,q+c))
    result = []
    for i,v in enumerate(x):
        n,s,q = joined[i]
        a,b,c = n,s,q
        for j in DAY[i]:
            if i==j:
                continue
            f,g,h = joined[j]
            a += f+1
            b += g+now[j][1]
            c += h+now[j][2]
        wide = values(v,a,b,c,p,native)
        narrow = values(v,n,s,q,p,native) if n else wide
        result.append(narrow+wide+[n])
    xmat = base.copy()
    xmat[:,CHANGED] = np.asarray(result,dtype="<f4")
    return xmat,28+sum(q[0]>0 for q in joined)

def dataset(a,b,c,terms,g,native):
    pieces = []
    calls = 0
    prior = {n:sha256() for n in (0,3,7)}
    goals = []
    questions = []
    for stage,raw,steps in (("A",a,4),("B",b,3),("C",c,5)):
        rows = {k:[] for k in ARMS}
        for col in range(g+1,371,10):
            seen = [] if stage=="A" else a[col][:112]
            if stage=="C":
                seen = seen+b[col][:84]
            theta = {n:summary(seen[max(0,len(seen)-28*n):]) for n in (0,3,7)}
            if stage=="C":
                for n,t in theta.items():
                    prior[n].update(pack(t))
            p,cut = terms[col]
            for i in range(0,28*steps,28):
                history = raw[col][:i]
                x = raw[col][i:i+28]
                baseline = columns(x,history,p)
                rows["S1x10"].append(baseline["slow"])
                for name,n in [("R0",0),("R3",3),("R7",7),("offset",7),("static",7)]:
                    if name=="static" and stage!="C":
                        rows[name].append(rows["R7"][-1])
                        continue
                    vec,partial = design(x,history,p,theta[n],int(name=="offset"),
                                         name=="static",baseline["flat"],native)
                    rows[name].append(vec)
                    calls += partial
                reduced = rows["R7"][-1].copy()
                reduced[:,CHANGED[3]] = reduced[:,CHANGED[2]]
                reduced[:,CHANGED[7]] = reduced[:,CHANGED[6]]
                rows["mean"].append(reduced)
                y = raw[col][i+28:i+56]
                if stage=="C":
                    questions.append((x,y,p,base_bits(x,cut)))
                else:
                    d = [abs(u-v) for u,v in zip(x,y,strict=True)]
                    z = sum(d)+28*p
                    goals.extend((v+p)/z for v in d)
        pieces.append({k:np.vstack(v) for k,v in rows.items()})
    train = {k:np.vstack([pieces[0][k],pieces[1][k]]) for k in ARMS}
    require(len(goals)==7252 and len(questions)==185,"split")
    require(np.array_equal(train["static"],train["R7"]),"common training")
    return train,goals,pieces[2],questions,calls,{n:h.hexdigest() for n,h in prior.items()}

def compute(parts,label,w,week,folder):
    require(label in ("retention","coverage") and w in range(3),"assignment")
    parse = retention if label=="retention" else coverage
    a,b,c = [parse(parts,w,k,n) for k,n in [("A",140),("B",112),("C",168)]]
    terms = prices(a)
    old = read_json(f"week_share_{label}{w}.json")
    records = [{} for i in range(10)]
    outputs = {}
    artifacts = {}
    fds = []
    try:
        rank = mapped(week,LOCK,"weekly",fds)["weekly_key"]
        kernel = mapped(folder,NATIVE,"calendar_moment",fds)["moment_error"]
        guard = limits(kernel)
        data = [dataset(a,b,c,terms,g,kernel) for g in range(10)]
        y = np.asarray([v for d in data for v in d[1]])
        fits = {}
        for arm in ARMS:
            features = np.vstack([d[0][arm] for d in data])
            key = "R7" if arm=="static" else arm
            if key not in fits:
                fits[key] = ExtraTreesRegressor(n_estimators=48,max_features=.75,min_samples_leaf=12,
                                                random_state=32150,n_jobs=1).fit(features,y)
            f = fits[key]
            model = encode(f)
            actions = []
            trace = sha256()
            for i,(_,_,dc,quests,_,_) in enumerate(data):
                scores = np.stack([t.predict(dc[arm]) for t in f.estimators_]).mean(axis=0).reshape(-1,28)
                r,act = evaluate(scores,quests,rank,trace)
                require(r[2]==old["groups"][i]["S1x10"][2],"quota")
                records[i][arm] = r
                actions.append(act)
            out = np.stack(actions)
            outputs[arm] = out
            artifacts[arm] = dict(training=sha256(model).hexdigest(),bytes=len(model),trace=trace.hexdigest(),
                                  nodes=sum(t.tree_.node_count for t in f.estimators_))
        require(artifacts["S1x10"]==old["artifacts"]["S1x10"],"baseline image")
        require(all(g["S1x10"]==p["S1x10"] for g,p in zip(records,old["groups"],strict=True)),"baseline")
    finally:
        while fds:
            os.close(fds.pop())
    def delta(first,second):
        diff = (outputs[first]!=outputs[second]).sum(axis=2)
        require(np.all(diff%2==0),"budget")
        return [int((diff>0).sum()),int(diff.sum())//2]
    changes = {k:delta(k,"R7") for k in ARMS}
    changes["R0-R3"] = delta("R0","R3")
    return dict(label=label,wave=w,code=fingerprint(Path(__file__)),weekly=LOCK,kernel=NATIVE,
                calls=sum(d[4] for d in data),keys=28*185*10*len(ARMS),checks=guard,changes=changes,
                artifacts=artifacts,groups=records,parameters=[d[5] for d in data])


if __name__=="__main__":
    parts,label,w,week,folder = sys.argv[1:]
    print(json.dumps(compute(Path(parts),label,int(w),Path(week),Path(folder)),
                     sort_keys=True,separators=(",",":")))
