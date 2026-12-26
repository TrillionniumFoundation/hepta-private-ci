"""Full-label ridge, two analytical gradients and cyclic integer repair. Public law only."""
from fractions import Fraction as Q
import json
from pathlib import Path
from statistics import median
import sys
import numpy as np
from scipy.optimize import minimize
from threadpoolctl import threadpool_limits

from . import fit as f
from moments import quantize
from prefix import root

s,p,a,check=f.s,f.p,f.a,f.check
NAMES=("before","sparse","ridge","grad_ridge","grad_margin","cyclic")
REPEATS=7


def data(examples,system):
    # Collapse identical design rows exactly, retaining their multiplicities.
    x=np.array([v for c in examples for v in c.vectors],np.float64)
    count=np.array([c.count for c in examples for _ in c.vectors],np.float64)
    y=np.array([m for c in examples for m in c.freq],np.float64)
    check(sum(count)==11*s.l.TOTAL)
    mat=np.array([z for z,_ in system],np.float64)
    rhs=np.array([v for _,v in system],np.float64)
    return x,count,y,mat,rhs


def ridge(inputs,base):
    x,c,y,_,_=inputs
    w0=np.asarray(base,dtype=float)/s.Q
    w=np.linalg.solve(x.T@(x*c[:,None])+4*np.eye(s.WIDTH),x.T@y+4*w0)
    return tuple(quantize(w[:,None])[0]),{"solves":1}


def gradient(inputs,base,margin):
    x,c,y,mat,rhs=inputs
    w0=np.asarray(base,dtype=float)/s.Q
    if margin:
        # Leave a rounding margin upper bounding sum_i |x_i|/2 after quantizing.
        guard=(np.abs(mat).sum(axis=1)/2+1)
        level=(rhs+guard)/s.Q
        def objective(w):
            err=np.maximum(level-mat@w,0.0)
            return float(err@err/2),-(mat.T@err)
    else:
        def objective(w):
            scores=x@w
            d=w-w0
            return float((scores@(c*scores)-2*scores@y+sum(y)+4*(d@d))/2),x.T@(c*scores-y)+4*d
    result=minimize(objective,w0,jac=True,method="L-BFGS-B",bounds=[(-8,8)]*s.WIDTH,
                    options=dict(maxiter=500,ftol=1e-15,gtol=1e-12,maxcor=10,maxls=40))
    return tuple(quantize(result.x[:,None])[0]),dict(iterations=int(result.nit),calls=int(result.nfev),
                                                    converged=bool(result.success))


def cyclic(system,base):
    point=list(base)
    updates=0
    for passes in range(1,101):
        done=True
        for row,b in system:
            missing=b-s.r.dot(row,point)
            if missing<=0:
                continue
            norm=s.r.dot(row,row)
            step=(missing+norm-1)//norm
            point=[min(s.BOUND,max(-s.BOUND,w+step*j)) for w,j in zip(point,row,strict=True)]
            done=False
            updates+=1
        if done:
            break
    return tuple(point),dict(passes=passes,updates=updates)


def methods(system,inputs,base,expected):
    def exact():
        patch,report=f.sparse.search(system,base)
        result=s.changed(base,patch)
        check(root(result)==expected["after"])
        return result,dict(radius=report["radius"])
    return {
        "before":lambda:(base,{}),
        "sparse":exact,
        "ridge":lambda:ridge(inputs,base),
        "grad_ridge":lambda:gradient(inputs,base,False),
        "grad_margin":lambda:gradient(inputs,base,True),
        "cyclic":lambda:cyclic(system,base)
    }


def benchmark(method,repetitions):
    records=[]
    reference=None
    for _ in range(repetitions):
        now=a.tick()
        item=method()
        records.append(a.elapsed(now))
        if reference is None:
            reference=item
        check(reference==item)
    median_ns={k:median(v[k] for v in records) for k in ("cpu","wall")}
    return *reference,dict(raw=records,median=median_ns)


def evaluate(model,prior,examples,system):
    delta=[w-u for w,u in zip(model,prior,strict=True)]
    changed=sum(int(bool(v)) for v in delta)
    active=sum(int(s.r.dot(vec,model)<margin) for vec,margin in system)
    result=s.measure(examples,model)
    hits=result["hits"]
    check((active==0)==(hits=={1:132,2:220,3:264}))
    net={n:str(Q(h,s.l.TOTAL)-Q(n+1,50)) for n,h in hits.items()}
    return dict(**result,model=root(model),changed=changed,radius=max(map(abs,delta)),
                failed=active,net=net,patch_bytes=changed*5,dense_bytes=s.WIDTH*4)


def run(repo):
    total=a.tick()
    heads,*_=p.build(repo)
    selected=json.loads((f.HERE/"selection.json").read_bytes())
    timing=dict(restore=a.elapsed(total))
    receipt={}
    with threadpool_limits(limits=1):
        stamp=a.tick()
        examples,system,_=s.build()
        timing["features"]=a.elapsed(stamp)
        stamp=a.tick()
        inputs=data(examples,system)
        timing["arrays"]=a.elapsed(stamp)
        timing["models"]={}
        for name in s.NAMES:
            prior=heads[name]
            expected=selected["edits"][name]
            check(root(prior)==expected["before"])
            methods_for_head=methods(system,inputs,prior,expected)
            check(tuple(methods_for_head)==NAMES)
            elapsed={}
            result={}
            for label,fn in methods_for_head.items():
                model,note,elapsed[label]=benchmark(fn,REPEATS)
                result[label]=dict(**evaluate(model,prior,examples,system),optimizer=note)
            receipt[name]=result
            timing["models"][name]=elapsed
    timing["total"]=a.elapsed(total)
    return dict(methods=NAMES,results=receipt,repetitions=REPEATS),timing


if __name__=="__main__":
    p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
