"""Apply fixed source/view choices with two arithmetic paths. No evaluation labels accepted."""
from hashlib import sha256
from pathlib import Path
import json
import sys
from time import perf_counter_ns

import numpy as np

from open_admit import bp,decisions,direct
from open_decoder import body,require
from open_stream import targets
from open_tasks import normalized
from ridge_solve import exact
from transfer_inputs import data,dictionary,digest,pack,report

SUBSETS = (23,31,63)
STATES = ("last","span","plain")


def labels(items):
    require(len(items)==64 and all(p=="train" for p,x,g in items),"train rows")
    return np.stack([targets(g) for p,x,g in items]).astype(np.int64)


def subset(tag,x):
    require(tag in SUBSETS and x.shape==(576,245),"input view")
    bits = tag>>2
    cols = [i for i in range(245) if bits>>(i%4)&1]
    return np.column_stack([x[:,cols],np.ones(len(x),np.int64)])


def rational(matrix,y):
    x,q = matrix[:64],matrix[64:]
    a = x@x.T+4*np.eye(64,dtype=np.int64)
    d,t = exact(a.tolist(),y.tolist())
    cross = (q@x.T).tolist()
    plan = []
    for row in cross:
        v = [sum(c*b[k] for c,b in zip(row,t,strict=True)) for k in range(4)]
        plan.append(sum(int(((2*a-d)<<24)>=-d)<<i for i,a in enumerate(v)))
    return plan


def evaluate(fn,x,y):
    z,q = x[:64].astype(np.float64),x[64:].astype(np.float64)
    y = y.astype(np.float64)
    start = perf_counter_ns()
    raw = fn(z,y,q)
    cost = perf_counter_ns()-start
    return list(map(pack,decisions(raw))),cost


def compare(x,y):
    out = {}
    checks = {}
    for k in SUBSETS:
        z = subset(k,x)
        precise = rational(z,y)
        floating,_ = evaluate(direct,z,y)
        checks[str(k)] = dict(unequal=sum(a!=b for a,b in zip(precise,floating,strict=True)),
                              exact=digest(precise),floats=digest(floating),columns=z.shape[1]-1)
        out["raw_"+str(k)] = precise
    return out,checks


def observe(folder,key,rows):
    directory = Path(folder)
    header = json.loads((directory/"info.json").read_bytes())
    v = np.load(directory/"frozen.npy",allow_pickle=False)
    require(header["key"]==key and header["suite"]==digest(rows) and
            v.shape==(576,3,960 if key=="s" else 1024) and v.dtype==np.dtype("<f8") and
            sha256(v.tobytes()).hexdigest()==header["hidden"],"frozen inputs")
    return v,header


def inputs(x,hidden):
    yield "text",normalized(x)
    for key,v in hidden.items():
        for j,name in enumerate(STATES):
            yield key+"_"+name,normalized(v[:,j])
    parts = [normalized(hidden[k][:,1])[:,:-1]/np.sqrt(2) for k in ("s","q")]
    yield "both_span",np.column_stack([*parts,np.ones(len(x))])


def fit(s,q,out):
    rows = data()
    x = dictionary(rows)
    y = labels(rows[:64])
    plans,checks = compare(x,y)
    hidden,meta = {},{}
    for key,folder in zip(("s","q"),(s,q),strict=True):
        hidden[key],meta[key] = observe(folder,key,rows)
    times = {}
    for name,z in inputs(x,hidden):
        require(z.shape[0]==576 and np.isfinite(z).all() and
                np.allclose(z[:,-1],1.) and (np.linalg.norm(z[:,:-1],axis=1)<=4+1e-9).all(),"scale")
        for method,fn in (("ridge",direct),("bp",bp)):
            tag = name+"_"+method
            plans[tag],times[tag] = evaluate(fn,z,y)
    require(len(plans)==19,"variants")
    v = dict(source=report(x,rows),raw=checks,hidden=meta,timing=times,plan=digest(plans))
    out.mkdir(mode=0o700)
    (out/"plans.json").write_bytes(body(plans)+b"\n")
    (out/"profiles.json").write_bytes(body(v)+b"\n")
    return v


if __name__=="__main__":
    print(body(fit(sys.argv[1],sys.argv[2],Path(sys.argv[3]))).decode())
