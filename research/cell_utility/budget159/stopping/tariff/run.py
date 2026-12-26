"""Prespecified timings for one shared dispatch table. Common costs are charged to every method."""
from hashlib import sha256
import os

import numpy as np

from ..gradient.run import models,ORDERS,timed,total,parse,save,read,require,inputs,incremental,apply,HERE
from .envelope import LAST,hull,lines,certify

SIZES = (1,32,1024,LAST+1)


def prices(n):
    if n==1:
        return np.array([640],dtype=np.int64)
    return np.rint(np.linspace(0,LAST,n)).astype(np.int64)


def prepare(t,lower,pieces):
    allrows = np.arange(len(lower),dtype=np.int64)
    left,active = [np.asarray([z[i] for z in pieces],dtype=np.int64) for i in (0,2)]
    def table(ids):
        x = np.asarray([[float(v) for v in lower[i]] for i in ids],dtype=np.float64)
        return t.from_numpy(x[:,0].copy()),t.from_numpy(x[:,1].copy()),ids
    return table(allrows),table(active),left


def predict(t,method,data,qs):
    wide,narrow,starts = data
    if method=="C":
        return narrow[2][np.searchsorted(starts,qs,side="right")-1]
    require(method in ("A","B","D"),"method")
    a,b,ids = narrow if method=="D" else wide
    qs = t.from_numpy(qs).to(dtype=t.float64)
    records = []
    for q in qs.split(256):
        scores = a+q[:,None]*b
        if method!="A":
            z = t.zeros_like(scores,requires_grad=True)
            (t.softmax(z,dim=1)*scores).sum().backward()
            with t.no_grad():
                z.add_(z.grad,alpha=z.shape[1])
            scores = z
        records.append(scores.argmax(dim=1))
    return ids[t.cat(records).numpy()]


def warm():
    import torch as t
    t.set_num_threads(1)
    d = prepare(t,[(1,-1),(-1,0)],[(0,2,0),(3,LAST,1)])
    for k in "ABCD":
        # No warmup grid tie.
        q = prices(32)
        require(np.array_equal(predict(t,k,d,q),(q>2).astype(np.int64)),"warm")
    return t


def replay(a,assets,k):
    return apply(a,assets,{"chosen":k})["chosen"]


def expected(a,assets,keys,win):
    # Independent tree reconstruction is charged as a common verification.
    from ..forest import collect
    ctx = assets[0]
    _,roots,events = collect(a,assets)
    table = {}
    for j,k in enumerate(keys):
        if k:
            for i,tree in events[k]:
                roots[i] = tree
        if j in win:
            table[j] = sha256(ctx.canonical(roots).encode()).hexdigest()
    return table


def study(a,t,assets,reverse):
    batches,build = timed(lambda:inputs(a,assets))
    keys = list(batches)
    require(len(keys)==490 and len(batches[0])==256,"past training")
    (boxes,_),pool = timed(lambda:incremental(batches,assets[7].w.summary))
    (lower,upper),linear = timed(lambda:lines(boxes))
    pieces,stack = timed(lambda:hull(lower))
    proof,checking = timed(lambda:certify(pieces,lower,upper))
    data,convert = timed(lambda:prepare(t,lower,pieces))
    truth = np.full(LAST+1,-1,dtype=np.int64)
    active = set()
    for l,r,i in pieces:
        truth[l:r+1] = i
        active.add(i)
    control = read(HERE,"training.json")["controls"]["free"]
    require(keys[truth[640]]==control and min(truth)>=0,"old price")
    targets,recapture = timed(lambda:expected(a,assets,keys,active))
    models_out,write = {},{}
    for j in sorted(active,reverse=reverse):
        row,cost = timed(lambda:replay(a,assets,keys[j]))
        require(row["trace"]==targets[j],"actual actor")
        models_out[str(j)] = dict(word=keys[j],**row)
        write[str(j)] = cost
    print("winners",len(active),sorted(active),flush=True)
    common = total(build,pool,linear,stack,checking,convert,recapture)
    groups,cycles = {},{}
    for n in (SIZES[::-1] if reverse else SIZES):
        q = prices(n)
        picked = truth[q]
        needed = sorted(map(int,set(picked)))
        base = total(common,*(write[str(j)] for j in needed))
        orders = [s[::-1] for s in reversed(ORDERS)] if reverse else ORDERS
        logs = []
        for order in orders:
            clocks = {}
            for k in order:
                answer,span = timed(lambda:predict(t,k,data,q))
                require(np.array_equal(answer,picked),"different policy")
                clocks[k] = dict(query=span,total=total(base,span))
            logs.append(dict(order=order,clocks=clocks))
        groups[str(n)] = dict(models=needed,sha256=sha256(picked.astype("<i8").tobytes()).hexdigest())
        cycles[str(n)] = dict(common=base,logs=logs)
        print("completed",n,flush=True)
    report = dict(segments=proof,archive=models_out,sizes=groups,worlds=256,price=640,word=control,
                  queries=LAST+1,candidates=len(keys),torch=str(t.__version__),threads=t.get_num_threads(),
                  payments=0,new_tasks=0)
    costs = dict(build=build,pool=pool,linear=linear,stack=stack,checking=checking,convert=convert,
                 recapture=recapture,common=common,write=write,cycles=cycles,reverse=reverse)
    return report,costs


if __name__=="__main__":
    a = parse()
    t,clock = timed(warm)
    with models(a) as (assets,_):
        require(os.environ["ORDER"] in ("reverse","forward"),"order")
        report,costs = study(a,t,assets,os.environ["ORDER"]=="reverse")
        save(a.out,"results.json",report)
        save(a.out,"times.json",dict(costs,startup=clock))
