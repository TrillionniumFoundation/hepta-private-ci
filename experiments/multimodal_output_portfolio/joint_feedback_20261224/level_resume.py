"""Use restricted masters to improve incumbents and retain global supports away from the incumbent."""
import json
import os
from pathlib import Path
import time

from level_refine import (np,linprog,Level,Book,Law,initialize,Pairs,torch,realized,
                          require,digest,read,DEN,check_sources)
from grid_stream import groups


def master(m,model,window,log):
    g,q=model
    p=m.p
    a=np.zeros((len(g)+len(p.b),p.n+1))
    a[:len(g),:-1]=-g*m.scale
    a[:len(g),-1]=1.
    a[len(g):,:-1]=p.A
    for method,tol,presolve in (("highs",1.e-9,True),("highs-ipm",1.e-8,True),("highs-ds",1.e-8,False)):
        fit=linprog(np.r_[np.zeros(p.n),-1.],A_ub=a,b_ub=np.r_[q*m.scale,p.b],
                    bounds=np.vstack((window,[-np.inf,np.inf])),method=method,
                    options=dict(dual_feasibility_tolerance=tol,primal_feasibility_tolerance=tol,presolve=presolve))
        if fit.success:
            break
        log.append([method,int(fit.status),len(g)])
    if not fit.success:
        raise ArithmeticError(log)
    dual=np.maximum(-fit.ineqlin.marginals,0.)
    total=dual[:len(g)].sum()
    require(total>0.,"weight")
    w=dual[:len(g)]/total
    mu=dual[len(g):]/(m.scale*total)
    c=w@g-p.A.T@mu
    # Price the entire box [0,1]^n here even after a restricted solve.
    # Never substitute the restricted objective or its box multipliers.
    ub=float(q@w+p.b@mu+np.maximum(c,0.).sum())
    target=fit.x[-1]/m.scale
    require(ub>=target-1.e-9,"dual residual")
    return p.feasible(fit.x[:-1]),target,ub,w


def restart(m,k,r):
    start=time.monotonic()
    p=m.p
    word=np.asarray(r["witness"] if "witness" in r else r["words"])
    center=realized(p,word)
    upper,lower=r["upper"],r["lower"]
    require(abs(m.integer(word,k)[0]-lower)<2.e-12,"initial")
    x=center
    radius=.12
    full=gains=stall=0
    model=None
    trace=[]
    log=[]
    for i in range(240):
        v,g,q=m.supports(x,k)
        if model is None:
            model=(g,q)
        else:
            a,b=model
            keep=w>1.e-13
            keep[:len(v)]=True
            keep[-96:]=True
            idx=np.argsort(v,kind="stable")[:16]
            model=np.vstack((a[keep],g[idx])),np.r_[b[keep],q[idx]]
        unrestricted=(i+1)%5==0 or stall>=4
        rad=1. if unrestricted else radius
        window=np.column_stack((np.maximum(0.,center-rad),np.minimum(1.,center+rad)))
        trial,b,ub,w=master(m,model,window,log)
        if unrestricted:
            full+=1
        upper=min(upper,ub)
        pick=None
        for a in ((1.,.25,.0625)if unrestricted else (1.,.5)):
            z=trial*a+center*(1.-a)
            candidate,_=p.settle(z)
            val=m.integer(candidate,k)[0]
            if pick is None or val>pick[0]:
                pick=val,candidate
            if val>lower+.55*max(0.,b-lower):
                break
        val,candidate=pick
        dx=val-lower
        ratio=dx/max(b-lower,1.e-14)
        if dx>1.e-14:
            word=candidate
            center=realized(p,word)
            lower=val
            gains+=1
            stall=0
        else:
            stall+=1
        if not unrestricted:
            if ratio>=.55:
                radius=min(.8,radius*1.6)
            if ratio<.08:
                radius=max(.0002,radius*.58)
        elif stall>=8:
            radius=.03
            stall=0
        x=trial
        require(upper>=lower-1.e-9,"global bracket")
        done=upper-lower<=max(5.e-9,.02*upper)
        if done or i==0 or (i+1)%10==0 or i==239:
            trace.append([i+1,lower,upper,radius,full,gains])
        if done:
            break
    fixed,post=m.integer(word,k)
    require(abs(fixed-lower)<2.e-12,"settlement")
    return dict(parent=p.i,variant=k,trace=trace,upper=upper,lower=lower,gap=upper-lower,
                post=post,resolved=done,initial=[r["lower"],r["upper"]],solver=log,
                words=word.tolist(),seconds=time.monotonic()-start)


@torch.no_grad()
def run():
    names=("level-partial.json","level-training.json","level_resume.py","grid_stream.py","level_refine.py",
           "LEVEL_RESUME.md","mixture_level.py","mixture.py","two_pair.py")
    hashes={k:digest(k)for k in names}
    partial,old=map(read,names[:2])
    for q in (partial,old):
        check_sources(q)
    ready={(t["parent"],t["variant"]):t for t in partial["reports"]}
    net,panel,_=initialize(False)
    g=groups(os.environ["GRID_ROOT"])
    book=Book(net,panel,Law(panel.tree))
    start=time.monotonic()
    reports=[]
    for i,row in reversed(list(enumerate(old["reports"]))):
        todo=[k for k in row if not row[k]["resolved"]]
        if not todo:
            continue
        m=Level(Pairs(book,i),g)
        for k in todo:
            r=ready.get((i,k),row[k])
            if not r["resolved"]:
                path=Path(os.environ["REFINE_PARTS"])/("resume-"+str(i)+"-"+k+".json")
                if not path.exists():
                    result=restart(m,k,r)
                    with path.open("x")as stream:
                        json.dump(dict(result=result,sources=hashes),stream,allow_nan=False)
                saved=read(path)
                require(saved["sources"]==hashes,"partial")
                r=saved["result"]
            require(i==r["parent"] and k==r["variant"],"order")
            fixed,post=m.integer(np.asarray(r["words"]),k)
            require(abs(fixed-r["lower"])<2.e-12 and abs(post-r["post"])<2.e-12,"witness")
            reports.append(r)
            print(i,k,r["resolved"],r["trace"][-1],len(r.get("solver",[])),
                  round(time.monotonic()-start,2),flush=True)
    require(len(reports)==31,"all unresolved")
    with Path("level-refinement.json").open("x")as stream:
        json.dump(dict(sources=hashes,reports=reports),stream,sort_keys=True,allow_nan=False,separators=(",",":"))


if __name__=="__main__":
    run()
