"""Price-conditioned distributions of errors against visible cache entries only."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import numpy as np
import sklearn

from coverage_check import raw_table as second
from quarter_bare import mapped
from retention_check import columns,raw_table as first
from weekly_enrich import fitted
from weekly_frozen import encode
from weekly_swap import LOCK,select
from weekly_verify import HERE,base_bits,choose,cost,fingerprint,prices,read_json,require

VIEWS = ("F","S","T","M","W")
ARMS = tuple(v+str(k) for v in VIEWS for k in (0,1))
CHANGE = [16,17,18,19,20,31,32,33,34]


def memory(current,history,p):
    # All London waves begin on Thursday. Group positions by workday and clock.
    now = np.asarray(current,dtype=np.int64).reshape(7,4)
    past = np.asarray(history,dtype=np.int64).reshape(-1,7,4)
    result = {v:np.empty((7,4,9),dtype="<f4") for v in ("T","M","W")}
    for days in ([0,1,4,5,6],[2,3]):
        n = len(days)
        own = now[days]
        other = own[np.arange(n)[None,:].repeat(n,axis=0)[~np.eye(n,dtype=bool)].reshape(n,n-1)]
        earlier = past[:,days,:].reshape(-1,4)
        for key in ("T","M","W"):
            if key=="T" or not len(earlier):
                samples = other
            else:
                prior = earlier if key=="M" else np.roll(earlier,1,axis=1)
                samples = np.concatenate([other,np.broadcast_to(prior,(n,*prior.shape))],axis=1)
            diff = samples-own[:,None,:]
            d = np.abs(diff)
            result[key][days] = np.stack([d.mean(axis=1)/p,(d>p).mean(axis=1),
                np.minimum(d,p).mean(axis=1)/p,np.minimum(d,4*p).mean(axis=1)/p,
                np.maximum(diff,0).mean(axis=1)/p,np.maximum(-diff,0).mean(axis=1)/p,
                (d==0).mean(axis=1),(2*d<=p).mean(axis=1),np.full_like(own,d.shape[1])],axis=2)
    return {k:v.reshape(28,9) for k,v in result.items()}


def design(x,history,p):
    previous = columns(x,history,p)
    views = dict(F=previous["flat"],S=previous["slow"])
    for key,table in memory(x,history,p).items():
        view = views["F"].copy()
        view[:,CHANGE] = table
        views[key] = view
    require(tuple(views)==VIEWS and all(x.shape==(28,35) for x in views.values()),"width")
    return views


def segment(raw,terms,g,n,training):
    matrices = {key:[] for key in VIEWS}
    targets = []
    requests = []
    for col in range(g+1,371,10):
        p,cut = terms[col]
        for step in range(0,28*n,28):
            x = raw[col][step:step+28]
            views = design(x,raw[col][:step],p)
            for key,view in views.items():
                matrices[key].append(view)
            y = raw[col][step+28:step+56]
            if training:
                d = np.abs(np.asarray(y)-np.asarray(x))
                z = d/(28*p+int(d.sum()))
                targets.append(np.column_stack([z,(28*z+2*(d>p))/30]))
            else:
                requests.append((x,y,p,base_bits(x,cut)))
    return {k:np.vstack(v) for k,v in matrices.items()},np.vstack(targets) if targets else requests


def grade(model,data,tasks,rank,trace):
    scores = np.stack([tree.predict(data) for tree in model.estimators_]).mean(axis=0).reshape(-1,28)
    fixed = np.rint(scores*10**6).astype("<i8")
    require(0<=fixed.min()<=fixed.max()<=10**6 and np.all(abs(fixed-10**6*scores)<=0.50000001),"integer")
    trace.update(fixed.tobytes())
    total = Counter()
    for values,real,(x,y,p,parent) in zip(fixed,scores,tasks,strict=True):
        integers = values.tolist()
        actions,_ = select(rank,integers,[0]*28,parent)
        a,b = choose(integers,parent),choose(real.tolist(),parent)
        require(actions==a and sum(a)==sum(parent),"native rank")
        m = sum(i!=j for i,j in zip(a,b,strict=True))//2
        regret = sum((j-i)*r for r,i,j in zip(real,a,b,strict=True))
        require(-1e-12<=regret<=m*1e-6+1e-12,"quantization")
        loss,hits = cost(x,y,p,a)
        trace.update(bytes(a))
        total.update(loss=loss,hits=hits,reads=sum(a),swaps=m)
    return [total[k] for k in ("loss","hits","reads","swaps")]


def study(parts,label,w,native,limit=10):
    require(label in ("retention","coverage") and 0<=w<3 and 1<=limit<=10,"scope")
    raw = first if label=="retention" else second
    a,b,c = [raw(parts,w,k,n) for k,n in [("A",140),("B",112),("C",168)]]
    terms = prices(a)
    ref = read_json(f"{label}_results{w}.json")["groups"]
    traces = {name:sha256() for name in ARMS}
    fits = {name:sha256() for name in ARMS}
    out = []
    handles = []
    try:
        rank = mapped(native,LOCK,"weekly",handles)["weekly_key"]
        for g in range(limit):
            ad,at = segment(a,terms,g,4,True)
            bd,bt = segment(b,terms,g,3,True)
            train = np.vstack((at,bt))
            require(train.shape==(7252,2),"training rows")
            cd,requests = segment(c,terms,g,5,False)
            record = {}
            for name in ARMS:
                key,j = name
                design = np.vstack((ad[key],bd[key]))
                target = train[:,int(j)]
                model = fitted("extra_direct",design,np.broadcast_to(target[:,None],(len(target),4)),32150+g)
                fits[name].update(encode(model))
                record[name] = grade(model,cd[key],requests,rank,traces[name])
                require(record[name][2]==ref[g]["G"]["reads"],"group quota")
            for arm,baseline in (("F0","flat"),("S0","slow")):
                require(record[arm][:3]==[ref[g][baseline][k] for k in ("loss","hits","reads")],"baseline")
            out.append(record)
    finally:
        while handles:
            os.close(handles.pop())
    return dict(label=label,wave=w,groups=out,code=fingerprint(Path(__file__)),kernel=LOCK,
                training={k:x.hexdigest() for k,x in fits.items()},
                trace={k:x.hexdigest() for k,x in traces.items()},
                results=fingerprint(HERE/f"{label}_results{w}.json"),
                numpy=np.__version__,sklearn=sklearn.__version__)


if __name__=="__main__":
    root,label,w,native,*count = sys.argv[1:]
    report = study(Path(root),label,int(w),Path(native),*(int(q) for q in count))
    print(json.dumps(report,sort_keys=True,separators=(",",":")))
