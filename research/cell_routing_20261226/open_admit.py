"""Fixed-admission experiment with exact source withdrawal and an explicit BP comparator."""
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter_ns

import numpy as np

from open_decoder import BASE,body,require
from open_stream import PrefixHead,audit_stream,direct,select,targets
from open_tasks import examples,features,fingerprint,normalized
from open_teacher import MODES,report

TEACHERS = ("s","q")
SCHEMES = ("s","q","both","first","twice_s","twice_q",
           "all_s","all_q","all_both","gold","empty")
NEURAL = ("both","first","gold")
FEATURES = ("text","s","q")
LIMIT = 64


def digest(v):
    return sha256(body(v)).hexdigest()


def read(root,key,items,parsed):
    folder = Path(root)
    trace = json.loads((folder/"actions.json").read_bytes())
    h = np.load(folder/"embeddings.npy",allow_pickle=False)
    lock = json.loads((folder/"report.json").read_bytes())
    require(lock["key"]==key and set(trace)==set(MODES),"teachers")
    require(h.dtype==np.dtype("<f4") and h.shape==(142,960 if key=="s" else 1024),"initial")
    require(digest(trace)==lock["traces"] and
            sha256(h.tobytes()).hexdigest()==lock["embeddings"],"input digest")
    require(report(trace)==lock["counts"],"observed coverage")
    for m in MODES:
        a = audit_stream(m,items,parsed,h,trace[m])
        require(a["trace"]==lock["online"][m]["trace"] and a["accepted"]==lock["online"][m]["accepted"]
                and a["pre"]==lock["online"][m]["pre"],"causal replay")
    return trace,normalized(h),lock


def received(s,q):
    items = list(examples())
    require(body(fingerprint())+b"\n"==(BASE/"open_tasks.json").read_bytes(),"catalog lock")
    _,text = features(items)
    sources = {key:read(f,key,items,text) for key,f in zip(TEACHERS,(s,q),strict=True)}
    inputs = {"text":text,**{key:v[1] for key,v in sources.items()}}
    rows = {m:{key:k[0][m] for key,k in sources.items()} for m in MODES}
    return items,inputs,rows,{key:k[2] for key,k in sources.items()}


def admitted(kind,catalog,logs,omit=None):
    # This function can receive ONLY the closed training window.
    require(len(catalog)==LIMIT and all(k=="train" for k,_,_ in catalog),"training boundary")
    require(kind in SCHEMES and omit in (*TEACHERS,None),"rule")
    require(set(logs)==set(TEACHERS) and all(len(x)==LIMIT for x in logs.values()),"teacher rows")
    source = kind.split("_")[-1]
    take = (source,) if source in TEACHERS else TEACHERS
    records = []
    for i,(_,_,goal) in enumerate(catalog):
        if kind=="gold":
            records.append((i,"gold",goal))
        elif kind!="empty":
            for k in take:
                if k==omit:
                    continue
                calls,why,ok,_ = logs[k][i]
                require(type(ok) is bool and why in ("finish","limit") and
                        ok==(why=="finish" and sorted(calls)==list(goal)),"decision")
                if ok or kind.startswith("all_"):
                    records.append((i,k,calls))
                    if kind.startswith("twice_"):
                        records.append((i,k,calls))
                    if kind=="first":
                        break
    return records


def data(accepted,x):
    require(all(0<=i<LIMIT for i,k,v in accepted),"training row")
    idx = np.array([i for i,k,v in accepted],np.int64)
    y = np.array([targets(v) for i,k,v in accepted],np.float64).reshape(-1,4)
    return x[idx],y


def decisions(scores):
    return [select(a) for a in scores]


def agree(left,right):
    gap = float(np.max(np.abs(left-right)))
    require(gap<1e-8 and decisions(left)==decisions(right),"equivalence")
    return gap


def incremental(z,y,query,verify=False):
    model = PrefixHead(z.shape[1],len(z))
    err = 0.
    scores = np.empty_like(y)
    for i,(r,t) in enumerate(zip(z,y,strict=True)):
        scores[i] = model.score(r)
        if verify:
            err = max(err,agree(scores[i:i+1],direct(z[:i],y[:i],r[None,:])))
        model.add(r,t)
    result = model.score(query)
    if verify:
        err = max(err,agree(result,direct(z,y,query)))
    return scores,result,err,model


def refit(z,y,query):
    p = np.empty_like(y)
    for i,r in enumerate(z):
        p[i] = direct(z[:i],y[:i],r[None,:])[0]
    return p,direct(z,y,query)


def withdrawn(kind,train,logs,x,omit):
    records = admitted(kind,train,logs)
    expected = admitted(kind,train,logs,omit)
    model = PrefixHead(x.shape[1],2*LIMIT)
    z,y = data(records,x)
    for r,t in zip(z,y,strict=True):
        model.add(r,t)
    # Delete all accepted entries of one source, from the highest index downward.
    keep = []
    for i in reversed(range(len(records))):
        if records[i][1]==omit:
            model.remove(i)
        else:
            keep.append(records[i])
    keep.reverse()
    old = set(keep)
    added = 0
    for entry in expected:
        if entry not in old:
            require(kind=="first" and entry[1]!=omit,"replacement")
            i,k,calls = entry
            model.add(x[i],targets(calls))
            keep.append(entry)
            added += 1
    require(sorted(keep)==sorted(expected) and model.n==len(expected),"active rows")
    nz,ny = data(expected,x)
    gap = agree(model.score(x),direct(nz,ny,x))
    return dict(before=len(records),after=len(expected),restored=added,error=gap)


def sigmoid(x):
    return 1/(1+np.exp(-np.clip(x,-700,700)))


def objective(params,x,y):
    a,b,c,d = params
    hidden = np.tanh(x@a+b)
    logits = hidden@c+d
    # Sum over the four targets, average over the number of records.
    err = (sigmoid(logits)-y)/len(y)
    lower = (err@c.T)*(1-hidden**2)
    return logits,[x.T@lower,lower.sum(axis=0),hidden.T@err,err.sum(axis=0)]


def init(d):
    rng = np.random.default_rng(631)
    return [rng.standard_normal((d,32))/np.sqrt(d),np.zeros(32),
            rng.standard_normal((32,4))/np.sqrt(32),np.zeros(4)]


def bp(z,y,query):
    # The input includes the common trailing constant plus the network's own biases.
    if not len(z):
        return np.zeros((len(query),4))
    p = init(z.shape[1])
    m,v = ([np.zeros_like(a) for a in p] for _ in range(2))
    for step in range(1,81):
        _,grad = objective(p,z,y)
        for j,g in enumerate(grad):
            m[j] = .9*m[j]+.1*g
            v[j] = .999*v[j]+.001*g*g
            p[j] -= .01*(m[j]/(1-.9**step))/(np.sqrt(v[j]/(1-.999**step))+1e-8)
    a,b,c,d = p
    return sigmoid(np.tanh(query@a+b)@c+d)


def latency(z,y,query):
    jobs = {"edits":lambda:incremental(z,y,query)[:2],
            "refit":lambda:refit(z,y,query),
            "terminal":lambda:(None,direct(z,y,query)),
            "bp":lambda:(None,bp(z,y,query))}
    keys = list(jobs)
    times = {k:[] for k in keys}
    expected = {k:fn() for k,fn in jobs.items()}
    if len(z):
        agree(expected["edits"][0],expected["refit"][0])
    for k in ("edits","refit"):
        agree(expected[k][1],expected["terminal"][1])
    for t in range(7):
        for k in keys[t%4:]+keys[:t%4]:
            begin = perf_counter_ns()
            a,b = jobs[k]()
            elapsed = perf_counter_ns()-begin
            if a is not None:
                require(np.array_equal(a,expected[k][0]),"prefix stability")
            require(np.array_equal(b,expected[k][1]),"output stability")
            times[k].append(elapsed)
    return {k:sorted(v)[3] for k,v in times.items()}
