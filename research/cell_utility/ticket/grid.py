"""Compiled finite-state sweeps vs literal action-by-action evaluation."""
import json
import sys
from pathlib import Path
import numpy as np
from scipy.sparse import vstack
from threadpoolctl import threadpool_limits

from . import selection as sl
from . import entry as en
from .recurrent import (need,SEEDS,hidden,digest,FIRST,K,HERE,bp,measured,prepare,history,
                        compare,aggregate,loop,group,old_only)
from .selection import steps,lookup,parts,project,scores,emission,gate,Fraction

TAILS = (1,2,4,8)


def train(root):
    prior,blocks = en.open_data(root,False)
    wide = {i:en.input_text(root,i) for i in range(8,16)}
    (bank,pair,order),first = measured(lambda:sl.screen(blocks,wide))
    (net,_,_),second = measured(lambda:sl.fit(blocks,wide,128,order))
    nb,cost = measured(lambda:sl.learn(pair,"main"))
    sel = json.loads((HERE/"selection_lock.json").read_bytes())
    ent = json.loads((HERE/"entry_lock.json").read_bytes())
    need(digest((*net[0],*net[1]))==sel["models"]["128"]["digest"])
    need(digest(nb)==ent["models"]["main"])
    return prior,blocks,wide,net,nb,dict(first=first,second=second,nb=cost)


def panel(blocks,wide,indices):
    text,xs,ys,lengths = [],[],[],[]
    for i in indices:
        (x,y,o),mask = blocks[i]
        keep = np.repeat(mask,np.diff(o))
        xs.append(x[keep])
        ys.append(y[keep])
        lengths.append(np.diff(o)[mask])
        text.append(wide[i][keep])
    return (np.vstack(xs),np.concatenate(ys),np.r_[0,np.cumsum(np.concatenate(lengths))]),vstack(text,format="csr")


def prepare_text(net,nb,m):
    return project(net,m),emission(nb,m),np.sqrt(np.maximum(1,np.diff(m.indptr)))


def view(base,net,nb,x,k,p,f,g):
    u,_ = prepare(x,p,np.zeros(len(p),dtype=bool),"closed")
    original = hidden(u,base[0])@base[1][:,:FIRST]
    h = scores(net,f,x,p,k)
    v,j = parts(lookup(nb,g,k,p)[:,0])
    return original,h[:,0,:FIRST],v,j,h[:,1].argmax(axis=1)


def compile_table(base,net,nb,x,o,text):
    need(np.all(x[:,:K+1]==0))
    f,g,size = text
    k = steps(o)
    options = [view(base,net,nb,x,k,np.full(len(x),h),f,g) for h in range(K+1)]
    return (*[np.stack(v,axis=1) for v in zip(*options,strict=True)],size)


def mix(a,b,q,t):
    raw = (1-q/4)*a+(q/4)*b
    raw[...,0] += t/25
    return raw.argmax(axis=-1)


def situations(o):
    return [(r,o[r]+t) for t in range(int(np.max(np.diff(o))))
            for r in (np.flatnonzero(t<np.diff(o)),)]


def path(data,old,order,norm,t):
    v,j,follow,size = data
    y = np.full(len(v),K,dtype=int)
    p = np.full(len(order[0][0]),K,dtype=int)
    s = np.zeros(len(p),dtype=bool)
    margin = np.zeros(len(v))
    for r,i in order:
        idx = i,p[r]
        h = v[idx]/size[i] if norm else v[idx]
        z = np.where(s[r],follow[idx],np.where(h>t,j[idx],old[idx]))
        p[r] = y[i] = z
        s[r] |= z>=FIRST
        margin[i] = h
    need(y.max()<K)
    return y,margin


def literal(base,net,nb,x,o,text,policy,known=None):
    # Same readouts, never score a counterfactual feedback state.
    f,g,size = text
    p = np.full(len(o)-1,K,dtype=int)
    s = np.zeros(len(p),dtype=bool)
    k = steps(o)
    q,t,norm,_,cut = policy
    out = np.full(len(x),K,dtype=int)
    for r,i in situations(o):
        a,b,v,j,c = view(base,net,nb,x[i],k[i],p[r],f[i],g[i])
        z = np.where(s[r],c,np.where((v/size[i] if norm else v)>cut,j,mix(a,b,q,t)))
        out[i] = z
        p[r] = z if known is None else known[i]
        s[r] |= p[r]>=FIRST
    return out


def summary(data,p,old):
    _,y,o = data
    a = group(y,p,o)
    ok = [int(((p==j)&(y==j)).sum()) for j in range(FIRST,K)]
    return dict(whole=int(a[:,0].sum()),legacy=int(a[old,0].sum()),hit=int(a[:,1].sum()),
                false=int(a[:,5].sum()),new=sum(ok),coverage=ok)


def qualify(row,ref,base):
    return (row["legacy"]>=base["legacy"]-20 and min(row["coverage"])>0
            and 4*row["new"]>=5*ref["new"] and 10*row["false"]<=9*ref["false"])


def choose(rows):
    def choice(allowed,constrained=True):
        ok = [j for j in allowed if rows[j]["accepted"]]
        best = ok if ok and constrained else allowed
        a = max(best,key=lambda j:(rows[j]["whole"],rows[j]["hit"],rows[j]["new"],-rows[j]["false"],-j))
        return a
    keys = list(range(len(rows)))
    fixed = [j for j in keys if rows[j]["policy"][:4]==[2,2,0,4]]
    need(len(fixed)==1)
    return dict(main=choice(keys),free=choice(keys,False),
                direct=choice([j for j in keys if rows[j]["policy"][0]==4]),fixed=fixed[0])


def sweep(data,compiled,cutlib,control,baseline):
    _,y,o = data
    order = situations(o)
    old = old_only(y,o)
    need(old.sum()==2081)
    rows = []
    for q in range(5):
        for t in range(5):
            z = mix(compiled[0],compiled[1],q,t)
            for norm in (0,1):
                always,v = path(compiled[2:],z,order,norm,np.inf)
                need(always.max()<FIRST)
                values = np.maximum.reduceat(v,o[:-1])[old].tolist()
                for tail in TAILS:
                    cut = cutlib.threshold(values,Fraction(tail,200))
                    pred,_ = path(compiled[2:],z,order,norm,cut)
                    summary_row = summary(data,pred,old)
                    rows.append(dict(policy=[q,t,norm,tail,cut],**summary_row,
                                     accepted=qualify(summary_row,control,baseline)))
    need(len(rows)==200)
    winners = choose(rows)
    return dict(winners=winners,rows=rows,baseline=baseline,bp6=control)


def check(data,base,net,nb,compiled,text,policy):
    x,y,o = data
    q,t,norm,_,cut = policy
    v = mix(compiled[0],compiled[1],q,t)
    p,_ = path(compiled[2:],v,situations(o),norm,cut)
    direct,timing = measured(lambda:literal(base,net,nb,x,o,text,policy))
    need(np.array_equal(direct,p))
    ref = literal(base,net,nb,x,o,text,policy,y)
    result = aggregate([compare(data,ref,p)])
    return result,timing


def calibrate(root,cuts):
    (prior,blocks,wide,net,nb,cost),cost_all = measured(lambda:train(root))
    data,m = panel(blocks,wide,(14,15))
    x,y,o = data
    text,t0 = measured(lambda:prepare_text(net,nb,m))
    info = dict(shared=cost,all_shared=cost_all,emission=t0)
    docs,bases = {},{}
    for seed in SEEDS:
        base,setup = measured(lambda:bp(prior,seed))
        bases[seed] = base
        compiled,t1 = measured(lambda:compile_table(base,net,nb,x,o,text))
        six,t2 = measured(lambda:en.train_bp(blocks,base,seed,6))
        old = old_only(y,o)
        ref,control = [summary(data,loop(model,k,x,o),old)
                       for k,model in (("closed",base),("bp",six))]
        search,t3 = measured(lambda:sweep(data,compiled,cuts,control,ref))
        need(search["winners"]==choose(search["rows"]))
        for j in set(search["winners"].values()):
            a = search["rows"][j]
            q,_ = check(data,base,net,nb,compiled,text,a["policy"])
            r = q["feedback"]
            need([a["whole"],a["hit"],a["false"],a["coverage"],a["legacy"]]==
                 [r["all"]["complete"],r["all"]["correct"],r["all"]["false_calls"],
                  r["correct"],r["legacy"]["complete"]])
        docs[seed] = dict(**search,base=digest(base),control=digest(six))
        info[str(seed)] = dict(base=setup,compile=t1,bp6=t2,search=t3)
        print("calibration",seed,search["winners"],file=sys.stderr,flush=True)
    return docs,info,bases,net,nb


def score(root,cuts):
    lock,_,bases,net,nb = calibrate(root,cuts)
    need(json.loads(json.dumps(lock))==json.loads((HERE/"grid_lock.json").read_bytes()))
    _,blocks = en.open_data(root,True)
    wide = {i:en.input_text(root,i) for i in range(16,20)}
    data,m = panel(blocks,wide,range(16,20))
    text,t = measured(lambda:prepare_text(net,nb,m))
    costs = dict(emission=t)
    reference = json.loads((HERE/"entry_score.json").read_bytes())
    docs = {}
    for seed,base in bases.items():
        a = lock[seed]
        k = str(seed)
        ref = reference[k]["scores"]
        x,y,o = data
        compiled,c = measured(lambda:compile_table(base,net,nb,x,o,text))
        costs[k] = dict(compile=c)
        report = {}
        for name,j in a["winners"].items():
            row = a["rows"][j]
            r,costs[k][name] = check(data,base,net,nb,compiled,text,row["policy"])
            checks = gate({**ref,"main":r})
            report[name] = dict(id=j,policy=row["policy"],calibrated=row["accepted"],
                                checks=checks,passed=all(checks.values()) and row["accepted"],**r)
        docs[seed] = report
    return docs,costs


if __name__=="__main__":
    root,public = map(Path,sys.argv[1:3])
    cuts,_ = en.deps(public)
    with threadpool_limits(limits=1):
        if sys.argv[3]=="fit":
            r,t,*_ = calibrate(root,cuts)
        else:
            need(sys.argv[3]=="score")
            r,t = score(root,cuts)
    def output(v):
        return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)
    Path(sys.argv[4]).write_text(output(t)+"\n")
    print(output(r))
