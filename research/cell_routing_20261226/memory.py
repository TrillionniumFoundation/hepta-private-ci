"""Causal lag memory and direct versus backpropagated readouts on locked public panels."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from math import comb
from pathlib import Path
import json
import sys
from time import process_time_ns as cpu

import numpy as np

from compact import Q, RIDGE, batch, development, q24, rls_block
from prefix import DOMAINS, HERE, load, require

VIEWS = ("base","clock","lag","actions","both")
SEEDS = (51,52,53)
MODELS = ("direct","bp51","bp52","bp53","vote")


def dump(d):
    return json.dumps(d,sort_keys=True,separators=(",",":")).encode()


def digest(x):
    return sha256(np.ascontiguousarray(x).tobytes()).hexdigest()


def project(data,view):
    require(view in VIEWS and data.actions<=16 and np.all(data.step<65536),"memory profile")
    parts = [data.x[:,:64]]
    n = len(data.y)
    take = np.arange(n)
    if view=="clock":
        parts.append(((data.step[:,None] >> np.arange(16))&1).astype(np.uint8))
    if view in ("lag","both"):
        prev = np.zeros((n,64),dtype=np.uint8)
        good = data.step>0
        prev[good] = parts[0][take[good]-1]
        parts.append(prev)
    if view in ("actions","both"):
        for j in range(1,5):
            good = take[data.step>=j]
            prev = np.zeros((n,16),dtype=np.uint8)
            prev[good,data.y[good-j]] = 1
            parts.append(prev)
    return np.column_stack((*parts,np.ones(n,dtype=np.uint8)))


def keys(x):
    return [r.tobytes() for r in np.packbits(x[:,:-1],axis=1,bitorder="little")]


def stats(x,y,k):
    z = x.astype(float)
    yhot = np.eye(k)[y]
    return np.vstack((z.T@z,yhot.T@z)).astype("<i8")


def close(m):
    n = m.shape[1]
    return np.linalg.solve(m[:n]+RIDGE*np.eye(n),m[n:].T)


def ridge(train,x):
    t = cpu()
    table = stats(x,train.y,train.actions)
    exact = close(table)
    primary = q24(exact)
    t1 = cpu()
    local = []
    for i in range(3):
        rows = train.teacher==i
        local.append(stats(x[rows],train.y[rows],train.actions))
    totals = sum(local)
    require(np.array_equal(totals,table) and np.array_equal(primary,q24(close(totals))),"merge")
    t2 = cpu()
    inv = np.eye(x.shape[1])/RIDGE
    w = np.zeros(exact.shape)
    episodes = 0
    for b in train.blocks():
        inv,w = rls_block(inv,w,x[b],train.y[b])
        episodes += 1
    r = q24(w)
    t3 = cpu()
    delta = np.max(np.abs(w-exact))
    require(delta<1e-8,"recursive error")
    return primary,dict(moments=digest(table),bytes_per_source=int(table.nbytes),
                        coefficients=int(primary.size),edits=episodes,
                        recursive_ticks=int(np.count_nonzero(primary!=r)),
                        distance_e15=int(round(float(delta)*1e15)),
                        times=[t1-t,t2-t1,t3-t2])


def init(d,k,seed):
    gen = np.random.default_rng(seed)
    first = gen.normal(size=(d,64))*np.sqrt(2/(d-1))
    first[-1] = 0
    return [first,gen.normal(size=(64,k))*np.sqrt(1/64),np.zeros((d,k))]


def forward(x,p):
    h = np.maximum(0.,x@p[0])
    return x@p[2]+h@p[1],h


def grad(x,y,p):
    z,h = forward(x,p)
    r = np.exp(z-z.max(1,keepdims=True))
    r /= r.sum(1,keepdims=True)
    r[np.arange(len(y)),y] -= 1
    r /= len(y)
    return [x.T@((r@p[1].T)*(h>0)),h.T@r,x.T@r]


def train_bp(train,x,seed):
    t = cpu()
    p = init(x.shape[1],train.actions,seed)
    m,v = ([np.zeros_like(r) for r in p] for _ in range(2))
    gen = np.random.default_rng(5000+seed)
    raw = x.astype(float)
    step = 0
    for _ in range(24):
        order = gen.permutation(len(x))
        for i in range(0,len(x),128):
            ix = order[i:i+128]
            g = grad(raw[ix],train.y[ix],p)
            step += 1
            for j in range(3):
                m[j] = .9*m[j]+.1*g[j]
                v[j] = .999*v[j]+.001*g[j]**2
                p[j] -= .003*(m[j]/(1-.9**step))/(np.sqrt(v[j]/(1-.999**step))+1e-8)
    return p,cpu()-t


def fitted(train,x):
    model = {}
    model["direct"],record = ridge(train,x)
    times = record.pop("times")
    gap = record.pop("distance_e15")
    for seed in SEEDS:
        model["bp"+str(seed)],n = train_bp(train,x,seed)
        times.append(n)
    hashes = {name:[digest(w.astype("<f8")) for w in p] for name,p in model.items() if name!="direct"}
    hashes["direct"] = [digest(model["direct"])]
    size = {name:sum(v.nbytes for v in p) for name,p in model.items() if name!="direct"}
    size["direct"] = model["direct"].nbytes
    size["vote"] = sum(size[k] for k in size if k.startswith("bp"))
    return model,dict(record,train=digest(x),weights=hashes,model_bytes=size),dict(
        distance_e15=gap,cpu_ns=times)


def predict(model,x):
    direct = x.astype(np.int64)@model["direct"]
    scores = dict(direct=direct)
    z = x.astype(float)
    for name,p in model.items():
        if name=="direct":
            continue
        raw = forward(z,p)[0]
        require(np.isfinite(raw).all() and np.max(np.abs(raw))<1e6,"bp range")
        scores[name] = np.rint(raw*Q).astype("<i8")
    order = {k:np.argsort(-v,axis=1,kind="stable").astype(np.uint8) for k,v in scores.items()}
    # Top-one vote ties go to the lowest ID. After removing that choice,
    # fill the rest by summed member ranks with the same stable ID rule.
    k = direct.shape[1]
    votes = sum(np.eye(k,dtype=np.uint8)[order[n][:,0]] for n in MODELS[1:4])
    ranks = sum(np.argsort(order[n],axis=1) for n in MODELS[1:4])
    ranks[np.arange(len(z)),votes.argmax(1)] = -1
    order["vote"] = np.argsort(ranks,axis=1,kind="stable").astype(np.uint8)
    return order


def self_buffer(model,x,data,view):
    """Replace only the added action buffers. Environment and base histories stay forced."""
    if view not in ("actions","both"):
        return {k:o[:,0] for k,o in predict(model,x).items()}
    out = {k:np.full(len(x),255,np.uint8) for k in MODELS}
    for t in range(int(data.step.max())+1):
        idx = np.flatnonzero(data.step==t)
        for name,y in out.items():
            z = x[idx].copy()
            z[:,-65:-1] = 0
            for j in range(1,min(4,t)+1):
                require((y[idx-j]<data.actions).all(),"state causality")
                z[np.arange(len(z)),z.shape[1]-65+16*(j-1)+y[idx-j].astype(int)] = 1
            out[name][idx] = predict(model,z)[name][:,0]
    require(all((y<data.actions).all() for y in out.values()),"self state")
    return out


def attribute(train_x,eval_x,data):
    old = set(keys(train_x))
    row = keys(eval_x)
    result = []
    for j in range(int(data.teacher.max())+1):
        keep = np.flatnonzero(data.teacher==j)
        counts = Counter((row[i],int(data.y[i])) for i in keep)
        best = {}
        for (x,_),n in counts.items():
            best[x] = max(n,best.get(x,0))
        conflicts = sum(len(set(row[b]))!=len(set(zip(row[b],data.y[b],strict=True)))
                        for b in data.blocks() if data.teacher[b.start]==j)
        result.append([len(keep),len(best),len(counts),sum(best.values()),conflicts,
                       sum(row[i] in old for i in keep)])
    return result


def paired(now,prior):
    require(len(now)==len(prior)>0,"paired")
    differences = [x-y for x,y in zip(now,prior,strict=True)]
    up,down = sum(d>0 for d in differences),sum(d<0 for d in differences)
    n = up+down
    p = min(Fraction(1),Fraction(2*sum(comb(n,j) for j in range(min(up,down)+1)),2**n))
    return [up,down,len(now)-n,str(sum(differences)/len(now)),str(p)]


def report(data,order,feedback,previous=None):
    top = order[:,0]
    hits = top==data.y
    best = (order[:,:3]==data.y[:,None]).any(1)
    self_hit = feedback==data.y
    rows,groups = [],[]
    for j in range(int(data.teacher.max())+1):
        keep = data.teacher==j
        tasks = [np.flatnonzero(keep & (data.group==i)) for i in np.unique(data.group[keep])]
        blocks = [b for b in data.blocks() if keep[b.start]]
        def frac(x):
            return [Fraction(int(x[i].sum()),len(i)) for i in tasks]
        def mean(x):
            return str(sum(frac(x))/len(tasks))
        def full(x):
            return int(sum(x[b].all() for b in blocks))
        values = frac(hits)
        score = [int(hits[keep].sum()),full(hits),str(sum(values)/len(tasks)),int(best[keep].sum()),
                 full(best),mean(best),int(self_hit[keep].sum()),full(self_hit),mean(self_hit),
                 int((feedback[keep]!=top[keep]).sum())]
        if previous is not None:
            score += paired(values,previous[j])
        rows.append(score)
        groups.append(values)
    return dict(source=rows,rank=digest(order),top=digest(top),feedback=digest(feedback)),groups


def experiment(train,data,frozen=None):
    require(not set(train.group)&set(data.group),"tasks")
    values,timers,base,record = {},{},{},{}
    for view in VIEWS:
        a = cpu()
        x = project(train,view)
        z = project(data,view)
        b = cpu()
        model,profile,resources = fitted(train,x)
        if frozen is not None:
            require(frozen[view]["profile"]==profile,"development models")
        c = cpu()
        orders = predict(model,z)
        d = cpu()
        feedback = self_buffer(model,z,data,view)
        e = cpu()
        summary = {}
        for name,order in orders.items():
            summary[name],groups = report(data,order,feedback[name],base.get(name))
            if view=="base":
                base[name] = groups
            record[view+"_"+name] = np.column_stack((order[:,0],feedback[name]))
        values[view] = dict(profile=profile,inputs=digest(z),coverage=attribute(x,z,data),metrics=summary)
        timers[view] = dict(resources,encode_ns=b-a,predict_all_ns=d-c,state_all_ns=e-d)
    return values,timers,record


def main(folder,dest,phase,prior=None):
    require(phase in ("dev","test") and (phase=="test")==bool(prior),"stage")
    dest.mkdir(mode=0o700)
    for d in DOMAINS:
        cols,train,dev = development(folder,d)
        lock = json.loads((prior/f"mem_dev_{d}.json").read_bytes()) if prior else None
        data = batch(load(folder,d,("score",)),cols) if prior else dev
        out,timer,_ = experiment(train,data,lock)
        (dest/f"mem_{phase}_{d}.json").write_bytes(dump(out)+b"\n")
        (dest/f"cpu_{phase}_{d}.json").write_bytes(dump(timer)+b"\n")


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],Path(sys.argv[4]) if len(sys.argv)>4 else None)
