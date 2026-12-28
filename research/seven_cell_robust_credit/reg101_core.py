"""Repair or bound the first rejected update of a pre-existing sign-coded trajectory."""
from time import process_time_ns as now
from hashlib import sha256
from collections import Counter
import json,sys
from pathlib import Path
import numpy as np
from scipy.optimize import linprog,minimize
from reg93_memory import restore,finish
from reg94_gate import load
from reg95_core import train
from reg98_core import output,state
from reg98_run import verify,passed
from reg100_core import adapt,series,context,TAG
from lineage_source import check,digest,wire

LEVEL=.50002
MULT=1<<24
DYADIC=1<<150


def reproduce(record):
    seed,_,(pin,events)=record
    items=series(seed)
    c=restore(train(items[:24],seed,8))
    history=[]
    for i,(n,meta,test) in enumerate(events[:-1]):
        check(n==24+i*8 and meta[0]=="ok")
        child,proof=adapt(c,items[n-8:n] if i else items[:24],seed,not i)
        check(meta==proof)
        c=restore(child)
        history.append(state(c))
    check(digest(history)==pin)
    n,meta,test=events[-1]
    batch=items[n-8:n]
    check(meta[0]!="ok" and n==len(c.supports)+8)
    candidate,x,w,signs=context(c,batch,False)
    return seed,n,items[:n],c,candidate,x,w,signs


def integer(t):
    a,b=float(t).as_integer_ratio()
    check(DYADIC%b==0)
    return a*(DYADIC//b)


def lower(x,w,signs,mu):
    # Exact integer evaluation of the squared-radius lower bound.
    linear=0
    cross=0
    square=0
    for j in range(3):
        d=[0]*65
        for vector,sgn,a in zip(x,signs[:,j],mu[:,j],strict=True):
            mass=round(max(0.,float(a))*MULT)
            if not mass:
                continue
            linear+=mass
            for k,v in enumerate(vector):
                d[k]+=int(sgn)*mass*integer(v)
        cross+=sum(dd*integer(v) for dd,v in zip(d,w[:,j],strict=True))
        square+=sum(dd*dd for dd in d)
    numerator=(linear*DYADIC**2-2*cross)*MULT-square
    den=(MULT*DYADIC)**2
    return max(0,numerator*1000//den)


def try_bit(x,w,s):
    g=x*s[:,None]
    need=LEVEL-g@w
    attempt=linprog(np.zeros(65),A_ub=-g,b_ub=-np.ones(len(g)),bounds=(None,None),method="highs-ds")
    if not attempt.success:
        check(attempt.status==2)
        # Look for a convex combination of signed rows equal to zero.
        cert=linprog(np.zeros(len(g)),A_eq=np.vstack((g.T,np.ones(len(g)))),
                     b_eq=np.r_[np.zeros(65),1.],bounds=(0,None),method="highs-ds")
        check(cert.success)
        return None,cert.x*20000.,np.flatnonzero(cert.x>1.e-10).tolist()
    def objective(delta):
        return .5*(delta@delta),delta
    opts={"maxiter":700,"ftol":1.e-10}
    constraints={"type":"ineq","fun":lambda d:g@d-need,"jac":lambda d:g}
    a=minimize(objective,np.zeros(65),method="SLSQP",jac=True,constraints=constraints,options=opts)
    check(np.isfinite(a.x).all() and np.isfinite(a.multipliers).all())
    return a.x,a.multipliers,None


def decide(record,fn):
    seed,n,group,parent,c,x,w,s=reproduce(record)
    previous=state(parent)
    start=now()
    bits=[try_bit(x,w[:,j],s[:,j]) for j in range(3)]
    mu=np.stack([b[1] for b in bits],axis=1)
    bound=lower(x,w,s,mu)
    zero=[(i,p[2]) for i,p in enumerate(bits) if p[2] is not None]
    common=dict(seed=seed,n=n,was=record[2][1][-1][1][0],lower=bound)
    if zero:
        check(bound>10000000 and state(parent)==previous)
        return dict(**common,status="dependency",support=zero)
    value=(w+np.stack([b[0] for b in bits],axis=1)).astype(np.float32)
    norm=float(np.linalg.norm(value-w))
    pre=float((s*(x@value)).min())
    common.update(norm=round(norm*1.e6),gap=round(pre*1.e6))
    if norm>100. or pre<.5:
        check(state(parent)==previous)
        return dict(**common,status="bounded" if bound>10000000 else "open")
    check(bound<=10000000)
    c.A[:,:3],c.a[:3]=value[:-1],value[-1]
    c.B,c.b=output(len(c.catalog)),np.zeros(len(c.catalog))
    c=finish(c,group[-8:],seed,parent,parent.parameters_digest(),TAG,1,8,start)
    c.training_receipt.update(state=state(c),constraints=n,rows=n,conversion=False,
                               solver="per-bit-slsqp",append_only=True)
    test,observed=verify(c,group,fn)
    check(passed(observed,n) and state(parent)==previous)
    return dict(**common,status="passed",check=observed,pin=state(test))


def run(folder):
    handles=[]
    fn=load(folder,handles)
    result={}
    for group in ("known","fresh"):
        cases=sum([json.loads(Path(f"reg100_{group}{j}.json").read_bytes()) for j in range(8)],[])
        check(len(cases)==128 and digest(cases)==json.loads(Path("reg100_summary.json").read_bytes())[group]["source"])
        results=[decide(r,fn) for r in cases]
        with Path(f"reg101_{group}.json").open("xb") as out:
            out.write(wire(results))
        result[group]=dict(source=digest(results),status=dict(Counter(r["status"] for r in results)))
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
