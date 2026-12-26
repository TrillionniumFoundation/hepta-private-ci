"""Merge token indicators and event transitions. No training in the scorer."""
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import json
import sys
import numpy as np
from threadpoolctl import threadpool_limits

from .recurrent import (FIRST,K,prepare,history,compare,aggregate,measured,loop,
                        teacher,digest,SEEDS,bp,batch,fresh,HERE,old_only,need)
from .source import get
from .fit import hidden
from .score import masks
from .wide import CONTEXT,BINS,load
from .guard import api

GROUPS = dict(main=(1,.5,.5,.25),user=(1,.5,0,0),no_text=(0,0,0,0))
PLANS = (*GROUPS,"zero","independent","pooled")


def deps(path):
    cuts = api(path)
    f = path/"first_transfer.py"
    need(sha256(f.read_bytes()).hexdigest()=="565292a40c2020a4d1d805e712c3529dff24745d176652810917ac1481a47cf5")
    import first_transfer
    need(Path(first_transfer.__file__).resolve()==f.resolve())
    return cuts,first_transfer


def open_data(root,test):
    prior,blocks,known,accepted = [],{},{},set()
    for i in range(20 if test else 16):
        a = get(root,i)
        x,y,o,keys = a["x"],a["y"][:,0].astype(int),a["offset"],a["keys"]
        need(y.min()>=0 and y.max()<K and np.all(x[:,:K+1]==0))
        if i<8:
            ok = old_only(y,o)
            keep = np.repeat(ok,np.diff(o))
            prior.append((batch((x,y,o),"masked_bp")[0][keep],y[keep]))
            accepted.update(keys[ok])
        else:
            mask = masks(accepted if i<16 else known,keys)
            blocks[i] = ((x,y,o),mask)
            accepted.update(keys)
        known.update(dict.fromkeys(keys))
    return prior,blocks


def input_text(root,i):
    m = load(root,i)[0][:,:CONTEXT].tocsr()
    need(m.has_canonical_format and np.all(m.data>0))
    m.data.fill(1.)
    return m


def steps(o):
    return np.minimum(9,np.arange(o[-1])-np.repeat(o[:-1],np.diff(o)))


def counts(data,m):
    x,y,o = data
    p,s = history(y,o)
    z = s.astype(int)
    step = steps(o)
    n = np.zeros((2,10,K+1,K),dtype=np.int64)
    np.add.at(n,(z,step,p,y),1)
    # Each cell is a sum of unit indicators. This is exact at the checked sizes.
    a = m.T@np.eye(2*K)[K*z+y]
    need(np.all(a>=0) and np.all(a==np.rint(a)) and len(y)<2**26)
    return n,a.astype(np.int64).reshape(CONTEXT,2,K)


def merged(records):
    n,a = [sum(keys) for keys in zip(*records,strict=True)]
    need(0<n.sum()<2**26 and n.min()>=0 and a.min()>=0)
    need((a<=n.sum(axis=(1,2))).all())
    return n,a


def verify(bank):
    n,a = merged(bank)
    def same(pair,other):
        need(all(np.array_equal(x,y) for x,y in zip(pair,other,strict=True)))
    same((n,a),merged(bank[::-1]))
    for i,(u,v) in enumerate(bank):
        same((n-u,a-v),merged(bank[:i]+bank[i+1:]))
    return dict(exits=len(bank),observations=n.sum(axis=(1,2)).tolist(),digest=digest((n,a)))


def learn(pair,kind):
    n,a = pair
    if kind=="pooled":
        n,a = n.sum(axis=0,keepdims=True),a.sum(axis=1,keepdims=True)
    mass = n.sum(axis=(1,2))
    universal = (mass+.5)/(mass.sum(axis=-1,keepdims=True)+K*.5)
    d = n.sum(axis=2)
    local = (d+16*universal[:,None,:])/(d.sum(axis=-1,keepdims=True)+16)
    trans = (n+16*local[:,:,None,:])/(n.sum(axis=-1,keepdims=True)+16)
    common = (a.sum(axis=2,keepdims=True)+.5)/(mass.sum(axis=1,keepdims=True)+1)
    ratio = (a+128*common)/(mass+128)/common
    w = np.log(ratio)*np.repeat(GROUPS.get(kind,GROUPS["main"]),BINS)[:,None,None]
    need(np.all(np.isfinite(w)) and np.allclose(trans.sum(axis=-1),1))
    return np.log(trans),w.reshape(CONTEXT,-1)


def emission(model,m):
    return (m@model[1]).reshape(m.shape[0],-1,K)


def parts(a):
    v = a[:,FIRST:].max(axis=1)-a[:,:FIRST].max(axis=1)
    j = a[:,FIRST:].argmax(axis=1)+FIRST
    return v,j


def lookup(model,e,k,p):
    return e+model[0][:,k,p,:].transpose(1,0,2)


def calibration(blocks,wide,base,model,cuts):
    values = []
    for i in (14,15):
        ((x,y,o),mask) = blocks[i]
        # Always run the old policy to the end, with no switch during calibration.
        pred = loop(base,"closed",x,o)
        p,_ = history(pred,o)
        z = lookup(model,emission(model,wide[i]),steps(o),p)
        v,j = parts(z[:,0])
        keep = mask&old_only(y,o)
        values.extend(np.maximum.reduceat(v,o[:-1])[keep].tolist())
    need(len(values)==2081)
    return cuts.threshold(values,Fraction(1,100))


def prepare_models(blocks,wide):
    bank = [counts(blocks[i][0],wide[i]) for i in range(8,14)]
    pair = merged(bank)
    model = learn(pair,"main")
    return bank,model


def setup(root,cuts):
    (prior,blocks),load_time = measured(lambda:open_data(root,False))
    wide,read = measured(lambda:{i:input_text(root,i) for i in range(8,16)})
    (bank,main),fit = measured(lambda:prepare_models(blocks,wide))
    models = dict(main=main)
    for name in ("user","no_text","pooled"):
        models[name] = learn(merged(bank),name)
    rules,times = {},dict(load=load_time,wide=read,fit=fit)
    for seed in SEEDS:
        base,t = measured(lambda:bp(prior,seed))
        threshold,cost = {},{}
        for name in GROUPS:
            threshold[name],cost[name] = measured(lambda:calibration(blocks,wide,base,models[name],cuts))
        rules[seed] = dict(cuts=threshold,base=digest(base))
        times[str(seed)] = dict(shared=t,calibrate=cost)
    lock = dict(rules=rules,counts=verify(bank),models={k:digest(m) for k,m in models.items()})
    return lock,times,models


def incumbent(base,x,p):
    u,_ = prepare(x,p,np.zeros(len(x),bool),"closed")
    return (hidden(u,base[0])@base[1][:,:FIRST]).argmax(axis=1)


def choose(base,mode,x,p,seen,z,cut):
    if mode=="pooled":
        return z[:,0].argmax(axis=1)
    v,j = parts(z[:,0])
    old = incumbent(base,x,p)
    action = np.where(v>cut,j,old)
    if mode=="independent":
        return action
    return np.where(seen,z[:,1].argmax(axis=1),action)


def replay(base,mode,model,e,x,o,cut):
    need(np.all(x[:,:K+1]==0))
    result = np.full(len(x),K,dtype=int)
    p = np.full(len(o)-1,K,dtype=int)
    s = np.zeros(len(p),dtype=bool)
    k = steps(o)
    for t in range(int(max(np.diff(o)))):
        r = np.flatnonzero(t<np.diff(o))
        i = o[r]+t
        z = lookup(model,e[i],k[i],p[r])
        action = choose(base,mode,x[i],p[r],s[r],z,cut)
        result[i] = action
        p[r] = action
        s[r] |= action>=FIRST
    need(result.max()<K)
    return result


def observed(base,mode,model,e,data,cut):
    x,y,o = data
    prev,s = history(y,o)
    z = lookup(model,e,steps(o),prev)
    return choose(base,mode,x,prev,s,z,cut),z,prev


def records(data,mask,base,p,z,out,cut,ledger):
    x,y,o = data
    v,j = parts(z[:,0])
    old = incumbent(base,x,p)
    follow = z[:,1].argmax(axis=1)
    array = [a.tolist() for a in (y,old,j,v,follow)]
    result = []
    for i in np.flatnonzero(mask):
        l,r = o[i:i+2]
        item = ledger.interval(*(v[l:r] for v in array),FIRST)
        need(item.accepts(cut)==bool(np.all(out[l:r]==y[l:r])))
        result.append(item)
    return result


def test_model(base,kind,model,blocks,wide,t,ledger):
    rows,eligible,times = [],[],[]
    for i in range(16,20):
        data,mask = blocks[i]
        x,y,o = data
        e,common = measured(lambda:emission(model,wide[i]))
        (ref,z,p),teacher_cost = measured(lambda:observed(base,kind,model,e,data,t))
        pred,loop_cost = measured(lambda:replay(base,kind,model,e,x,o,t))
        a,b,d = compare(data,ref,pred)
        rows.append((a[mask],b[mask],d[mask]))
        times.append([common,teacher_cost,loop_cost])
        if kind not in ("pooled","independent"):
            eligible.extend(records(data,mask,base,p,z,pred,t,ledger))
    report = aggregate(rows)
    if eligible:
        oracle = ledger.ceiling(eligible,41)
        need(len(eligible)==4700 and sum(oracle["reasons"].values())==586)
        limit = -np.inf if oracle["cut"] is None else oracle["cut"]
        need(sum(a.accepts(limit) for a in eligible)==oracle["total"])
        report["capacity"] = oracle
    return report,times


def train_bp(blocks,base,seed,count):
    p = base
    for i in range(8,8+count):
        data,_ = blocks[i]
        u,_,_ = batch(data,"bp")
        p = fresh(p,(u,data[1]),seed,i,epochs=1)
    return p


def basic(p,mode,blocks):
    rows,times = [],[]
    for i in range(16,20):
        data,mask = blocks[i]
        a,ta = measured(lambda:teacher(p,mode,data))
        b,tb = measured(lambda:loop(p,mode,data[0],data[2]))
        x,y,d = compare(data,a,b)
        rows.append((x[mask],y[mask],d[mask]))
        times.append([ta,tb])
    return aggregate(rows),times


def gate(scores):
    a = scores["main"]["feedback"]
    checks = dict(protected=scores["closed"]["feedback"]["all"]["complete"]-a["legacy"]["complete"]<=41,
                  covered=min(a["correct"])>0)
    for k in ("bp6","bp8"):
        b = scores[k]["feedback"]
        checks[k+"_complete"] = a["all"]["complete"]>b["all"]["complete"]
        checks[k+"_new"] = sum(a["correct"])>sum(b["correct"])
        checks[k+"_false"] = a["all"]["false_calls"]<=b["all"]["false_calls"]
    return checks


def score(root,cuts,ledger):
    lock,_,models = setup(root,cuts)
    pins = json.loads((HERE/"entry_lock.json").read_bytes())
    need(json.loads(json.dumps(lock))==pins)
    prior,blocks = open_data(root,True)
    wide,read = measured(lambda:{i:input_text(root,i) for i in range(16,20)})
    ref = json.loads((HERE/"recurrent.json").read_bytes())
    output,times = {},dict(read=read)
    for seed in SEEDS:
        key = str(seed)
        base = bp(prior,seed)
        need(digest(base)==pins["rules"][key]["base"])
        scores,trace = {},{}
        scores["closed"],trace["closed"] = basic(base,"closed",blocks)
        for count in (6,8):
            name = f"bp{count}"
            p,c = measured(lambda:train_bp(blocks,base,seed,count))
            scores[name],details = basic(p,"bp",blocks)
            trace[name] = dict(fit=c,predict=details)
        need(scores["bp8"]==ref[key]["scores"]["bp"]["end"])
        need(scores["closed"]==ref[key]["scores"]["closed"]["end"])
        for mode in PLANS:
            m = mode if mode in models else "main"
            t = 0 if mode in ("pooled","zero") else pins["rules"][key]["cuts"][m]
            scores[mode],trace[mode] = test_model(base,mode,models[m],blocks,wide,t,ledger)
        tests = gate(scores)
        output[seed] = dict(scores=scores,checks=tests,passed=all(tests.values()))
        times[key] = trace
        print("replayed",key,file=sys.stderr,flush=True)
    return output,times


if __name__=="__main__":
    root,public = map(Path,sys.argv[1:3])
    cuts,ledger = deps(public)
    with threadpool_limits(limits=1):
        if sys.argv[3]=="fit":
            r,c,_ = setup(root,cuts)
        else:
            need(sys.argv[3]=="score")
            r,c = score(root,cuts,ledger)
    def output(v):
        return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)
    Path(sys.argv[4]).write_text(output(c)+"\n")
    print(output(r))
