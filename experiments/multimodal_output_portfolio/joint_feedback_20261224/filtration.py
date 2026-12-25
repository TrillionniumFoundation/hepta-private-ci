"""Freeze randomized and deterministic paid-information orders on the 20 training laws."""
import base64
import json
import os
from pathlib import Path
import time
import zlib
import numpy as np

from tariff import match,PRICES,prepare,outcomes,read,require,digest,check_sources,apply
from optional_motion import Price,U,V,BASE
from grid_stream import groups
from filtration_math import Geometry,prices
from filtration_lp import solve,value,Q

KEYS=("static","pooled","robust","deterministic")
N=12


def encode(x):
    y=np.rint(x*Q).astype("<u4")
    require(np.array_equal(x,y/Q) and (y<=Q).all() and (y.sum(-1)==Q).all(),"allocation")
    return base64.b64encode(zlib.compress(y.tobytes(),9)).decode("ascii")


def decode(code,c):
    a=np.frombuffer(zlib.decompress(base64.b64decode(code,validate=True)),"<u4").reshape(N,len(PRICES),c,3)
    require((a<=Q).all() and (a.sum(-1)==Q).all(),"units")
    return a/Q


def references():
    plan=read("tariff-plans.json")
    old=read("demand-plans.json")
    check_sources(plan)
    check_sources(old)
    matrix=np.array([r["top"]["2"]["static"]["route"]for r in plan["reports"]])
    require(matrix.shape==(N,len(PRICES)) and matrix.max()<=5,"price-only")
    ids=np.array([[match(i)[j%3]for j in a]for i,a in enumerate(matrix)])
    return ids,matrix//3,old


def offers(p,choice,controls,j):
    mask=controls[j]["optional"][1]
    a,b=p.choices(PRICES[j]/256.)
    return np.stack([p.close[choice],p.pool(b)[choice],p.pool(np.where(mask,b,a))[choice]],-1)


def book(p,choice,actions):
    # Vectorise only the actual providers for this announced price.
    v=(p.early[choice]+2*p.step(U(V(actions,p.b2),p.before)))/3.
    u=(p.start[choice]+3*p.root(U(V(v,p.b1),p.r0)))/4.
    return U(V(u,p.b0),BASE)@p.g[0].prob


def evaluate(s,y,w,ids,controls,plans):
    p=Price(s,y,w,"recursive")
    out={k:[]for k in plans}
    out["relaxed"]=[]
    for j in range(len(PRICES)):
        h=ids[:,j]
        items=offers(p,h,controls,j)
        out["relaxed"].append(book(p,h,items.max(-1)))
        for k,row in plans.items():
            out[k].append(book(p,h,(items*row[:,j]).sum(-1)))
    return {k:np.mean(v,0)for k,v in out.items()}


def train_only(s,y,g,ids,rules,frozen):
    t=time.monotonic()
    geo=Geometry(s,g)
    controls,lost=apply(frozen,s)
    require(s.codes==frozen["codes"] and not any(lost),"known")
    n=geo.G[2].n
    p=Price(s,y,np.ones(len(g))/len(g),"recursive")
    static=np.repeat(np.eye(3)[rules][:,:,None,:],n,axis=2)
    pool=[]
    for j in range(6):
        x=offers(p,ids[:,j],controls,j)
        pool.append(np.eye(3)[x.argmax(2)])
    pooled=np.stack(pool,1)
    plans={"static":static,"pooled":pooled,"robust":np.empty_like(static),"deterministic":np.empty_like(static)}
    reports=[]
    laws={k:[]for k in KEYS}
    for m,h in enumerate(ids):
        rows=[prices(geo,y[:,i],controls[j]["optional"][1][i],PRICES[j]/256.,rules[m,j])
              for j,i in enumerate(h)]
        ticks,pure,diag=solve(geo,rows,static[m])
        plans["robust"][m]=ticks/Q
        plans["deterministic"][m]=pure
        for k,x in plans.items():
            laws[k].append(value(geo,rows,x[m]))
        reports.append(dict(**diag,pooled=float(laws["pooled"][m].min()),
                            splits=[r[-1]for r in rows]))
        print(m,diag["robust"],diag["upper"],diag["mixed"],round(time.monotonic()-t,2),flush=True)
    # Hold prices, policy and the activation law fixed during each complete reprice.
    rng=np.random.default_rng(25541)
    alpha=np.vstack([np.eye(20),np.full((1,20),.05),rng.dirichlet(np.ones(20),16),
                     rng.dirichlet(np.full(20,.12),16)])
    seen={k:[]for k in (*KEYS,"relaxed")}
    for mix in alpha:
        v=evaluate(s,y,mix[g]/np.bincount(g)[g],ids,controls,plans)
        for k,x in v.items():
            seen[k].append(x-v["static"])
    slacks={}
    for k,x in laws.items():
        err=np.array(seen[k])-alpha@np.array(x).T
        slacks[k]=float(err.min())
        require(slacks[k]>=-1.e-10,"mixture")
    for m,r in enumerate(reports):
        for k in KEYS:
            v=np.asarray(seen[k])[:,m]
            r[k+"_vertex"]=float(v[:20].min())
            r[k+"_full"]=float(v[20])
            r[k+"_mixed"]=float(v[21:].min())
        r["relaxed_upper"]=float(np.min(np.asarray(seen["relaxed"])[:20,m]))
        require(r["robust"]<=r["relaxed_upper"]+1.e-11 and
                abs(seen["relaxed"][20][m]-seen["pooled"][20][m])<1.e-12,"bounds")
    return dict(reports=reports,slacks=slacks,codes=s.codes,ids=ids.tolist(),rules=rules.tolist(),
                orders={k:encode(x)for k,x in plans.items()},draws=len(alpha))


def run(root):
    t=time.monotonic()
    dest=Path("filtration-orders.json")
    require(not dest.exists(),"fresh")
    names=("FILTRATION.md","filtration_math.py","filtration_lp.py","filtration.py",
           "tariff.py","tariff-plans.json","demand-plans.json","demand_plans.py","demand_eval.py",
           "optional_motion.py","grid_stream.py","tree_policy.py")
    hashes={k:digest(k) for k in names}
    ids,rules,frozen=references()
    code,train,states=prepare()
    g=groups(root)
    s,y,*_=outcomes(code,train,states,train)
    a=train_only(s,y,g,ids,rules,frozen)
    require(all(digest(k)==v for k,v in hashes.items()),"source")
    with dest.open("x")as f:
        json.dump(dict(**a,seconds=time.monotonic()-t,sources=hashes),f,indent=2,sort_keys=True,allow_nan=False)
        print(file=f)
    print(a["slacks"],time.monotonic()-t,flush=True)


if __name__=="__main__":
    run(Path(os.environ["GRID_ROOT"]))
